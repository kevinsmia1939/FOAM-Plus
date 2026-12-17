# SPDX-License-Identifier: LGPL-3.0-or-later
"""Drift-flux settings for Foundation and OpenCFD cases."""

import os

import FreeCAD
from FoamPlus import CfdTools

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
            "MenuText": FreeCAD.Qt.QT_TRANSLATE_NOOP("CfdOF_DriftFluxSetup", "Drift flux setup"),
            "ToolTip": FreeCAD.Qt.QT_TRANSLATE_NOOP("CfdOF_DriftFluxSetup", "Configure settling and packing for drift-flux solvers"),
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

    def selectFluid(self, selected, other):
        # Both menus have the same two fluids after the empty entry.
        index = selected.currentIndex()
        previous = other.blockSignals(True)
        try:
            other.setCurrentIndex(3 - index if index > 0 else 0)
        finally:
            other.blockSignals(previous)
        self.error.clear()
        self.updateUI()

    def updateUI(self, *_):
        form = self.form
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
        form.packingHelp.setVisible(foundation_drift)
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
