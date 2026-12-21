# SPDX-License-Identifier: LGPL-3.0-or-later
"""Drift-flux settings for Foundation and OpenCFD cases."""

import math
import os

import FreeCAD
from FoamPlus import CfdTools
from FoamPlus.Solve import InitialFill

if FreeCAD.GuiUp:
    import FreeCADGui
    from PySide import QtGui


FIELDS = {
    "DriftSpeed": "driftSpeed",
    "DriftExponent": "driftExponent",
    "DriftSteadyMethod": "driftSteadyMethod",
    "DriftSettlingModel": "settlingModel",
    "DriftPackingFraction": "packingFraction",
    "DriftPackingExponent": "packingExponent",
    "DriftGreen": "greenPacking",
    "DriftGelFraction": "gelFraction",
    "DriftSigma0": "sigma0",
    "DriftGreenExponent": "greenExponent",
}


# OpenCFD reads these from transportProperties and the alpha solver dictionary.
# Keep separate properties so switching solvers preserves both sets of settings.
OPENCFD_FIELDS = {
    "DriftVelocityModel": (["simple", "general"], "Relative velocity model"),
    "DriftAlphaMax": (1.0, "Maximum solids fraction"),
    "DriftA1": (10.0, "Second exponent a1"),
    "DriftResidualAlpha": (0.0, "Residual volume fraction"),
    "DriftViscosityModel": (["slurry", "plastic", "BinghamPlastic"], "Mixture viscosity"),
    "DriftPlasticCoeff": (0.001, "Viscosity coefficient (Pa·s)"),
    "DriftPlasticExponent": (1.0, "Viscosity exponent"),
    "DriftMuMax": (1.0, "Maximum viscosity (Pa·s)"),
    "DriftBinghamCoeff": (1.0, "Yield stress coefficient (Pa)"),
    "DriftBinghamExponent": (1.0, "Yield stress exponent"),
    "DriftBinghamOffset": (0.0, "Yield stress offset"),
    "DriftAlphaCorr": (1, "Volume fraction correctors"),
    "DriftAlphaSubCycles": (1, "Volume fraction subcycles"),
    "DriftLimiterIter": (7, "Limiter iterations"),
    "DriftMulesCorr": (True, "Semi-implicit MULES"),
    "DriftApplyPrevCorr": (False, "Reuse previous correction"),
}


def openCfdSettings(values):
    """Validate active OpenCFD coefficients and supply defaults for older cases."""
    result = {key: values.get(key, default[0] if isinstance(default, list) else default)
              for key, (default, _) in OPENCFD_FIELDS.items()}
    for key, (default, label) in OPENCFD_FIELDS.items():
        value = result[key]
        if isinstance(default, list) and value not in default:
            raise ValueError(f"Unknown {label.lower()}.")
        if type(default) is int and (type(value) is not int or value < 1):
            raise ValueError(f"{label} must be a positive integer.")
    if not 0 < result["DriftAlphaMax"] <= 1:
        raise ValueError("Maximum solids fraction must be above 0 and at most 1.")
    if result["DriftVelocityModel"] == "general":
        if not values["DriftExponent"] < result["DriftA1"] < math.inf:
            raise ValueError("Set a1 above a to keep the specified settling direction.")
        if not 0 <= result["DriftResidualAlpha"] < result["DriftAlphaMax"]:
            raise ValueError("Residual volume fraction must be nonnegative and below the maximum.")
    if result["DriftViscosityModel"] != "slurry":
        if not 0 < result["DriftMuMax"] < math.inf:
            raise ValueError("Maximum viscosity must be positive.")
        for key in ("DriftPlasticCoeff", "DriftPlasticExponent"):
            if not 0 <= result[key] < math.inf:
                raise ValueError("Plastic viscosity coefficients must be finite and nonnegative.")
        if result["DriftViscosityModel"] == "BinghamPlastic":
            if not (0 <= result["DriftBinghamCoeff"] < math.inf and
                    0 <= result["DriftBinghamExponent"] < math.inf and math.isfinite(result["DriftBinghamOffset"])):
                raise ValueError("Check the yield stress coefficient, exponent and offset.")
    if not result["DriftMulesCorr"]:
        result["DriftApplyPrevCorr"] = False
    return result


def addProperties(obj):
    addObjectProperty = CfdTools.addObjectProperty
    addObjectProperty(obj, "DriftSteadyMethod", ["SIMPLE", "Local time stepping"],
                      "App::PropertyEnumeration", "Drift flux", "Foundation steady solution method")
    addObjectProperty(obj, "DriftSettlingModel", ["Simple", "MichaelsBolger"],
                      "App::PropertyEnumeration", "Drift flux", "Foundation relative velocity model")
    addObjectProperty(obj, "DriftPackingFraction", 0.60, "App::PropertyFloat", "Drift flux",
                      "Maximum dispersed volume fraction for warnings and the Michaels-Bolger settling cutoff")
    addObjectProperty(obj, "DriftPackingExponent", 2.0, "App::PropertyFloat", "Drift flux",
                      "Michaels-Bolger exponent on the remaining packing capacity")
    addObjectProperty(obj, "DriftGreen", False, "App::PropertyBool", "Drift flux",
                      "Enable Foundation Green packing dispersion")
    addObjectProperty(obj, "DriftGelFraction", 0.5, "App::PropertyFloat", "Drift flux",
                      "Volume fraction above which packing dispersion activates")
    addObjectProperty(obj, "DriftSigma0", 0.003, "App::PropertyFloat", "Drift flux",
                      "Green compressive stress scale divided by density (m²/s²)")
    addObjectProperty(obj, "DriftGreenExponent", 16.0, "App::PropertyFloat", "Drift flux",
                      "Green compressive stress exponent")
    addObjectProperty(obj, "DriftSpeed", 0.001, "App::PropertyFloat", "Drift flux",
                      "Dilute settling speed in m/s (negative for rising particles)")
    addObjectProperty(obj, "DriftExponent", 4.0, "App::PropertyFloat", "Drift flux",
                      "Hindered settling exponent a in 10^(-a alpha)")


def getDriftFluxObject(analysis):
    return CfdTools.getModelOfType(analysis, "CfdDriftFlux") if analysis is not None else None


def validateFluids(fluids, suspension, carrier):
    if len(fluids) != 2:
        raise ValueError("Drift flux requires exactly two Fluid Properties objects. "
                         "Use FOAM-Plus → Add fluid properties to add a missing fluid.")
    if suspension not in fluids or carrier not in fluids or suspension == carrier:
        raise ValueError("Choose the suspension fluid and carrier fluid in FOAM-Plus → Drift flux setup.")
    if suspension.Label == carrier.Label:
        raise ValueError("Give the two fluids different labels for the OpenFOAM phase names.")


def makeCfdDriftFlux(analysis):
    existing = getDriftFluxObject(analysis)
    if existing is not None:
        return existing
    physics = CfdTools.getPhysicsModel(analysis)
    obj = analysis.Document.addObject("App::FeaturePython", "DriftFlux")
    obj.Label = "Drift flux"
    CfdDriftFlux(obj)
    for name in FIELDS:
        if hasattr(physics, name):
            setattr(obj, name, getattr(physics, name))
    if FreeCAD.GuiUp:
        ViewProviderCfdDriftFlux(obj.ViewObject)
    analysis.addObject(obj)
    analysis.NeedsCaseRewrite = True
    return obj


class CfdDriftFlux:
    Type = "CfdDriftFlux"

    def __init__(self, obj):
        obj.Proxy = self
        self.onDocumentRestored(obj)

    def onDocumentRestored(self, obj):
        addProperties(obj)
        kinds = {list: "Enumeration", float: "Float", int: "Integer", bool: "Bool"}
        for name, (default, label) in OPENCFD_FIELDS.items():
            CfdTools.addObjectProperty(obj, name, default, "App::Property" + kinds[type(default)], "OpenCFD", label)
        for name, description in (("SuspensionFluid", "Dispersed phase"), ("CarrierFluid", "Continuous phase")):
            CfdTools.addObjectProperty(obj, name, None, "App::PropertyLink", "Drift flux", description)
            obj.setEditorMode(name, 1)

    def dumps(self):
        return None

    def loads(self, state):
        pass


class CommandCfdDriftFluxSetup:
    def GetResources(self):
        return {
            "Pixmap": os.path.join(CfdTools.getModulePath(), "Gui", "Icons", "driftflux.svg"),
            "MenuText": FreeCAD.Qt.QT_TRANSLATE_NOOP("FoamPlus_DriftFluxSetup", "Drift flux setup"),
            "ToolTip": FreeCAD.Qt.QT_TRANSLATE_NOOP("FoamPlus_DriftFluxSetup", "Configure settling and packing for drift-flux solvers"),
        }

    def IsActive(self):
        analysis = CfdTools.getActiveAnalysis()
        return analysis is not None and getattr(CfdTools.getPhysicsModel(analysis), "Phase", None) == "DriftFlux"

    def Activated(self):
        analysis = CfdTools.getActiveAnalysis()
        gui_doc = FreeCADGui.getDocument(analysis.Document)
        if gui_doc.getInEdit():
            return
        obj = getDriftFluxObject(analysis)
        if obj is None:
            analysis.Document.openTransaction("Create Drift flux setup")
            obj = makeCfdDriftFlux(analysis)
            analysis.Document.recompute()
            analysis.Document.commitTransaction()
        gui_doc.setEdit(obj.Name)


class ViewProviderCfdDriftFlux:
    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, view):
        from pivy import coin
        # An active display mode keeps the tree icon visible without drawing geometry.
        view.addDisplayMode(coin.SoGroup(), "Standard")

    def getDisplayModes(self, view):
        return ["Standard"]

    def getDefaultDisplayMode(self):
        return "Standard"

    def getIcon(self):
        return os.path.join(CfdTools.getModulePath(), "Gui", "Icons", "driftflux.svg")

    def updateData(self, obj, prop):
        analysis = CfdTools.getParentAnalysisObject(obj)
        if analysis is not None and not analysis.Proxy.loading:
            analysis.NeedsCaseRewrite = True

    def doubleClicked(self, vobj):
        gui_doc = FreeCADGui.getDocument(vobj.Object.Document)
        if not gui_doc.getInEdit():
            gui_doc.setEdit(vobj.Object.Name)
        return True

    def setEdit(self, vobj, mode):
        self.taskd = TaskPanelCfdDriftFlux(vobj.Object)
        FreeCADGui.Control.showDialog(self.taskd)
        return True

    def unsetEdit(self, vobj, mode):
        FreeCADGui.Control.closeDialog()
        self.taskd = None

    def dumps(self):
        return None

    def loads(self, state):
        pass


class TaskPanelCfdDriftFlux:
    def __init__(self, obj):
        self.obj = obj
        analysis = CfdTools.getParentAnalysisObject(obj)
        physics = CfdTools.getPhysicsModel(analysis)
        self.solver = CfdTools.getSolver(analysis)
        self.foundation = physics.SolverChoice == "incompressibleDriftFlux"
        self.opencfd = physics.SolverChoice == "driftFluxFoam"
        self.steady = self.foundation and physics.Time == "Steady"
        self.form = form = FreeCADGui.PySideUic.loadUi(
            os.path.join(CfdTools.getModulePath(), "Gui", "TaskPanelDriftFlux.ui"))
        active = physics.Phase == "DriftFlux"
        solver = {"incompressibleDriftFlux": "incompressibleDriftFlux (Foundation)",
                  "driftFluxFoam": "driftFluxFoam (OpenCFD)"}.get(physics.SolverChoice, "Automatic")
        form.setWindowTitle("Drift flux setup")
        form.driftHelp.setText(solver + " — " + physics.Time + "\n" + form.driftHelp.text()
                               if active else "Select a drift-flux solver in Physics Model to use these settings.")
        self.analysis = analysis
        fluids = CfdTools.getMaterials(analysis)
        for combo, selected in ((form.suspensionFluid, obj.SuspensionFluid), (form.carrierFluid, obj.CarrierFluid)):
            combo.addItem("Select fluid…", "")
            for fluid in fluids:
                combo.addItem(fluid.Label, fluid.Name)
            if selected in fluids:
                combo.setCurrentIndex(combo.findData(selected.Name))
            combo.setEnabled(len(fluids) == 2)
        form.suspensionFluid.currentIndexChanged.connect(
            lambda index: self.selectFluid(form.suspensionFluid, form.carrierFluid))
        form.carrierFluid.currentIndexChanged.connect(
            lambda index: self.selectFluid(form.carrierFluid, form.suspensionFluid))
        for name, field in FIELDS.items():
            widget = getattr(form, field)
            value = getattr(obj, name)
            if isinstance(value, str):
                widget.addItems(obj.getEnumerationsOfProperty(name))
                widget.setCurrentText(value)
                widget.currentIndexChanged.connect(self.updateUI)
            elif isinstance(value, bool):
                widget.setChecked(value)
                widget.toggled.connect(self.updateUI)
            else:
                widget.setValue(value)

        # Keep the existing InitialiseFields properties as the single source
        # of initial conditions for saved documents and the case writer.
        self.initial = CfdTools.getInitialConditions(analysis)
        self.fractions = dict(self.initial.VolumeFractions) if self.initial else {}
        self.side = QtGui.QComboBox()
        self.side.addItems(InitialFill.SIDES)
        self.side.setCurrentText(getattr(self.initial, "SettlingSide", "Uniform"))
        self.mean = QtGui.QDoubleSpinBox()
        self.mean.setDecimals(12)
        self.mean.setRange(0, 1)
        self.mean.setSingleStep(0.01)
        self.mean.setToolTip("Suspension volume divided by total fluid volume, averaged over the entire mesh.")
        self.bed = QtGui.QDoubleSpinBox()
        self.bed.setDecimals(6)
        self.bed.setRange(0, 0.999999)
        self.bed.setSingleStep(0.01)
        self.bed.setSpecialValueText("Automatic")
        self.bed.setValue(getattr(self.initial, "BedFraction", 0.0))
        self.bed.setToolTip("Automatic uses the maximum solids fraction, or 0.6 when the maximum is 1.")
        form.layout().insertRow(3, "Initial distribution", self.side)
        form.layout().insertRow(4, "Overall volume fraction", self.mean)
        form.layout().insertRow(5, "Bed solids fraction", self.bed)
        self.side.currentIndexChanged.connect(self.updateUI)
        self.loadFraction()
        self.mean.valueChanged.connect(self.editFraction)

        self.openControls = {}
        if self.opencfd:
            for name, (default, label) in OPENCFD_FIELDS.items():
                value = getattr(obj, name)
                if isinstance(default, list):
                    control = QtGui.QComboBox()
                    control.addItems(default)
                    control.setCurrentText(value)
                    control.currentIndexChanged.connect(self.updateUI)
                elif isinstance(default, bool):
                    control = QtGui.QCheckBox()
                    control.setChecked(value)
                    control.toggled.connect(self.updateUI)
                elif isinstance(default, int):
                    control = QtGui.QSpinBox()
                    control.setRange(1, 100000)
                    control.setValue(value)
                else:
                    control = QtGui.QDoubleSpinBox()
                    control.setDecimals(9)
                    fraction = name in ("DriftAlphaMax", "DriftResidualAlpha")
                    control.setRange(-1e6 if name == "DriftBinghamOffset" else 0, 1 if fraction else 1e9)
                    control.setSingleStep(0.01 if fraction else 0.001 if name == "DriftPlasticCoeff" else 0.1)
                    control.setValue(value)
                control.setObjectName(name)
                form.layout().addRow(label, control)
                self.openControls[name] = control

        # Solver Job Control edits the same numerical properties.
        self.controls = {}
        if self.steady and self.solver is not None:
            for name, label, maximum in (
                    ("DriftAlphaStep", "Concentration step (s)", 1e9),
                    ("URelaxation", "Velocity relaxation", 1),
                    ("pRelaxation", "Pressure relaxation", 1),
                    ("PseudoMaxDeltaT", "Maximum local step (s)", 1e9),
                    ("PseudoMaxCo", "Maximum local Courant number", 10000)):
                control = QtGui.QDoubleSpinBox()
                control.setDecimals(12 if name in ("DriftAlphaStep", "PseudoMaxDeltaT") else 6)
                control.setRange(10 ** -control.decimals(), maximum)
                control.setSingleStep(0.001 if maximum == 1e9 else 0.01)
                value = getattr(self.solver, name)
                control.setValue(getattr(value, "Value", value))
                form.layout().addRow(label, control)
                self.controls[name] = control
        self.error = QtGui.QLabel()
        self.error.setWordWrap(True)
        form.layout().addRow(self.error)
        self.updateUI()
        if len(fluids) != 2:
            self.error.setText("Drift flux requires exactly two Fluid Properties objects. "
                               "Use FOAM-Plus → Add fluid properties to add a missing fluid.")
        form.setEnabled(active)

    def loadFraction(self):
        combo = self.form.suspensionFluid
        self.mean.setEnabled(bool(combo.currentData()))
        previous = self.mean.blockSignals(True)
        try:
            self.mean.setValue(FreeCAD.Units.Quantity(self.fractions.get(combo.currentText(), "0")).Value)
        finally:
            self.mean.blockSignals(previous)

    def editFraction(self, value):
        self.fractions[self.form.suspensionFluid.currentText()] = str(value)

    def selectFluid(self, selected, other):
        # Both menus have the same two fluids after the empty entry.
        index = selected.currentIndex()
        previous = other.blockSignals(True)
        try:
            other.setCurrentIndex(3 - index if index > 0 else 0)
        finally:
            other.blockSignals(previous)
        self.loadFraction()
        self.error.clear()
        self.updateUI()

    def updateUI(self, *_):
        form = self.form
        settled = self.side.currentIndex() > 0
        self.bed.setVisible(settled)
        form.layout().labelForField(self.bed).setVisible(settled)
        sand = form.suspensionFluid.currentText().lower() == "sand"
        form.packingLabel.setText("Maximum sand fraction" if sand else "Maximum solids fraction")
        foundation_drift = self.foundation
        form.greenPacking.setVisible(foundation_drift)
        for widget in (form.gelFractionLabel, form.gelFraction, form.sigma0Label, form.sigma0,
                       form.greenExponentLabel, form.greenExponent):
            widget.setVisible(foundation_drift and form.greenPacking.isChecked())
        form.settlingModelLabel.setVisible(foundation_drift)
        form.settlingModel.setVisible(foundation_drift)
        packed = foundation_drift and form.settlingModel.currentText() == 'MichaelsBolger'
        form.packingLabel.setVisible(foundation_drift)
        form.packingFraction.setVisible(foundation_drift)
        form.packingHelp.setVisible(foundation_drift or self.opencfd)
        if self.opencfd:
            controls = self.openControls
            general = controls["DriftVelocityModel"].currentText() == "general"
            viscosity = controls["DriftViscosityModel"].currentText()
            form.layout().labelForField(controls["DriftAlphaMax"]).setText(form.packingLabel.text())
            for key, control in controls.items():
                visible = True
                if key in ("DriftA1", "DriftResidualAlpha"):
                    visible = general
                elif key.startswith("DriftPlastic") or key == "DriftMuMax":
                    visible = viscosity != "slurry"
                elif key.startswith("DriftBingham"):
                    visible = viscosity == "BinghamPlastic"
                elif key == "DriftApplyPrevCorr":
                    visible = controls["DriftMulesCorr"].isChecked()
                control.setVisible(visible)
                form.layout().labelForField(control).setVisible(visible)
            form.speedLabel.setText("Drift speed scale V0 (m/s)" if general else "Settling speed (m/s)")
            help_text = ("General uses two exponential terms. Drift is zero at or below the residual fraction."
                         if general else "Simple reduces settling speed as the suspension becomes denser.")
            form.packingHelp.setText(help_text + " The maximum fraction sets the MULES transport bound. "
                                     "Calibrate model coefficients for your suspension.")
        if foundation_drift:
            help_text = ("Michaels–Bolger slows settling to zero at the maximum fraction." if packed else
                         "Simple settling continues above the maximum fraction.")
            if form.greenPacking.isChecked():
                help_text += " Green dispersion resists accumulation above the gel fraction."
            form.packingHelp.setText(help_text + " FOAM-Plus warns if the maximum is exceeded. "
                                     "Transport can still raise the local fraction.")
        form.packingExponentLabel.setVisible(packed)
        form.packingExponent.setVisible(packed)
        form.exponentLabel.setVisible(not packed)
        form.driftExponent.setVisible(not packed)
        form.driftMethodLabel.setVisible(self.steady)
        form.driftSteadyMethod.setVisible(self.steady)
        simple = form.driftSteadyMethod.currentText() == "SIMPLE"
        for name, control in self.controls.items():
            visible = simple != name.startswith("Pseudo")
            control.setVisible(visible)
            form.layout().labelForField(control).setVisible(visible)

    def accept(self):
        form = self.form
        if not form.isEnabled():
            return self.reject()
        doc = self.obj.Document
        suspension = doc.getObject(form.suspensionFluid.currentData())
        carrier = doc.getObject(form.carrierFluid.currentData())
        try:
            validateFluids(CfdTools.getMaterials(self.analysis), suspension, carrier)
            options = {}
            for name, control in self.openControls.items():
                if control.isHidden():
                    continue
                if isinstance(control, QtGui.QComboBox):
                    options[name] = control.currentText()
                elif isinstance(control, QtGui.QCheckBox):
                    options[name] = control.isChecked()
                else:
                    options[name] = control.value()
            if self.opencfd:
                openCfdSettings(dict(options, DriftExponent=form.driftExponent.value()))
            if self.side.currentIndex():
                limit = options["DriftAlphaMax"] if self.opencfd else form.packingFraction.value()
                InitialFill.bed_fraction(self.mean.value(), limit, self.bed.value())
        except ValueError as err:
            self.error.setText(str(err))
            return False
        if (self.foundation and form.greenPacking.isChecked()
                and form.settlingModel.currentText() == "MichaelsBolger"
                and form.gelFraction.value() >= form.packingFraction.value()):
            self.error.setText("Set the gel fraction below the maximum solids fraction.")
            return False
        doc.openTransaction("Configure drift flux")
        try:
            self.obj.SuspensionFluid = suspension
            self.obj.CarrierFluid = carrier
            if self.initial is None and (self.side.currentIndex() or self.fractions):
                from FoamPlus.Solve.CfdInitialiseFlowField import makeCfdInitialFlowField
                self.initial = makeCfdInitialFlowField()
                self.analysis.addObject(self.initial)
            if self.initial is not None:
                CfdTools.storeIfChanged(self.initial, "SettlingSide", self.side.currentText())
                CfdTools.storeIfChanged(self.initial, "BedFraction", self.bed.value())
                CfdTools.storeIfChanged(self.initial, "VolumeFractions", self.fractions)
            for name, value in options.items():
                CfdTools.storeIfChanged(self.obj, name, value)
            for name, field in FIELDS.items():
                widget = getattr(form, field)
                if widget.isHidden():
                    continue
                if hasattr(widget, "currentText"):
                    value = widget.currentText()
                elif hasattr(widget, "isChecked"):
                    value = widget.isChecked()
                else:
                    value = widget.value()
                CfdTools.storeIfChanged(self.obj, name, value)
            for name, control in self.controls.items():
                if not control.isHidden():
                    value = control.value()
                    if name in ("DriftAlphaStep", "PseudoMaxDeltaT"):
                        value = FreeCAD.Units.Quantity(value, FreeCAD.Units.Unit("s"))
                    if getattr(self.solver, name) != value:
                        setattr(self.solver, name, value)
            doc.recompute()
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        FreeCADGui.getDocument(doc).resetEdit()
        return True

    def reject(self):
        FreeCADGui.getDocument(self.obj.Document).resetEdit()
        return True


if FreeCAD.GuiUp:
    CfdTools.registerCommand("DriftFluxSetup", CommandCfdDriftFluxSetup())
