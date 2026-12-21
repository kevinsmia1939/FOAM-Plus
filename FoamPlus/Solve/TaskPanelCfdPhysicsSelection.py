# SPDX-License-Identifier: LGPL-3.0-or-later
# SPDX-FileCopyrightText: © 2017 Johan Heyns (CSIR) <jheyns@csir.co.za>
# SPDX-FileCopyrightText: © 2017 Oliver Oxtoby (CSIR) <ooxtoby@csir.co.za>
# SPDX-FileCopyrightText: © 2017 Alfred Bogaers (CSIR) <abogaers@csir.co.za>
# SPDX-FileCopyrightText: © 2019 Oliver Oxtoby <oliveroxtoby@gmail.com>
# SPDX-FileCopyrightText: © 2022 Jonathan Bergh <bergh.jonathan@gmail.com>
# SPDX-FileCopyrightText: © 2026 Kavin Teenakul <andythe_great@protonmail.com>
# SPDX-FileNotice: Part of the FOAM-Plus addon.

################################################################################
#                                                                              #
#   This program is free software; you can redistribute it and/or              #
#   modify it under the terms of the GNU Lesser General Public                 #
#   License as published by the Free Software Foundation; either               #
#   version 3 of the License, or (at your option) any later version.           #
#                                                                              #
#   This program is distributed in the hope that it will be useful,            #
#   but WITHOUT ANY WARRANTY; without even the implied warranty of             #
#   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.                       #
#                                                                              #
#   See the GNU Lesser General Public License for more details.                #
#                                                                              #
#   You should have received a copy of the GNU Lesser General Public License   #
#   along with this program; if not, write to the Free Software Foundation,    #
#   Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301, USA.        #
#                                                                              #
################################################################################

import os
import os.path
import FreeCAD
from FreeCAD import Units
if FreeCAD.GuiUp:
    import FreeCADGui
    from FoamPlus.PreviewShapes import DirectionPreview, inputVector, previewCentre
from FoamPlus import CfdTools
from FoamPlus.Solve import CfdDriftFlux, CfdMppic, SolverSelection
from FoamPlus.CfdTools import getQuantity, setQuantity, storeIfChanged


RANS_MODELS = ['kOmegaSST', 'kEpsilon', 'SpalartAllmaras', 'kOmegaSSTLM']
DES_MODELS = ['kOmegaSSTDES', 'kOmegaSSTDDES', 'kOmegaSSTIDDES', 'SpalartAllmarasDES', 'SpalartAllmarasDDES',
              'SpalartAllmarasIDDES']
LES_MODELS = ['kEqn', 'Smagorinsky', 'WALE']


class TaskPanelCfdPhysicsSelection:
    def __init__(self, obj):
        FreeCADGui.Selection.clearSelection()
        self.sel_server = None
        self.obj = obj
        self.form = FreeCADGui.PySideUic.loadUi(os.path.join(CfdTools.getModulePath(), 'Gui', "TaskPanelPhysics.ui"))

        self._applyingSolver = True
        for name in SolverSelection.PRESETS:
            self.form.solverComboBox.addItem(SolverSelection.label(name), name)
        self.form.solverComboBox.setCurrentIndex(self.form.solverComboBox.findData(obj.SolverChoice))

        self.form.radioButtonSteady.toggled.connect(self.updateUI)
        self.form.radioButtonTransient.toggled.connect(self.updateUI)
        self.form.radioButtonSinglePhase.toggled.connect(self.updateUI)
        self.form.radioButtonDriftFlux.toggled.connect(self.updateUI)
        self.form.radioButtonFreeSurface.toggled.connect(self.updateUI)
        self.form.radioButtonMultiRegion.toggled.connect(self.updateUI)
        if hasattr(self.form.checkBoxIsothermal, "checkStateChanged"):
            self.form.checkBoxIsothermal.checkStateChanged.connect(self.updateUI)
            self.form.viscousCheckBox.checkStateChanged.connect(self.updateUI)
            self.form.srfCheckBox.checkStateChanged.connect(self.updateUI)
        else:
            self.form.checkBoxIsothermal.stateChanged.connect(self.updateUI)
            self.form.viscousCheckBox.stateChanged.connect(self.updateUI)
            self.form.srfCheckBox.stateChanged.connect(self.updateUI)
        self.form.radioButtonLaminar.toggled.connect(self.updateUI)
        self.form.radioButtonRANS.toggled.connect(self.updateUI)
        self.form.radioButtonDES.toggled.connect(self.updateUI)
        self.form.radioButtonLES.toggled.connect(self.updateUI)

        self.form.checkBoxReacting.toggled.connect(self.updateUI)
        self.load()
        self.form.solverComboBox.currentIndexChanged.connect(self.applySolver)
        self.applySolver()
        self.centre = previewCentre(obj)
        self.preview = DirectionPreview(self, self.previewVectors)

    def previewVectors(self):
        if self.form.gravityFrame.isEnabled():
            yield 'orange', self.centre, inputVector(self.form, 'g')
        if self.form.srfFrame.isEnabled():
            axis = inputVector(self.form, 'inputSRFAxis')
            yield 'blue', inputVector(self.form, 'inputSRFCoR'), axis * float(
                self.form.inputSRFRPM.property('quantity'))

    def load(self):

        # Time
        if self.obj.Time == 'Steady':
            self.form.radioButtonSteady.toggle()
        elif self.obj.Time == 'Transient':
            self.form.radioButtonTransient.toggle()

        # Phase
        if self.obj.Phase == 'Single':
            self.form.radioButtonSinglePhase.toggle()
        elif self.obj.Phase == 'DriftFlux':
            self.form.radioButtonDriftFlux.toggle()
        elif self.obj.Phase == 'FreeSurface':
            self.form.radioButtonFreeSurface.toggle()
        elif self.obj.Phase == 'MultiRegion':
            self.form.radioButtonMultiRegion.toggle()

        # Flow
        self.form.checkBoxIsothermal.setChecked(self.obj.Flow == 'Isothermal')
        self.form.checkBoxHighMach.setChecked(self.obj.Flow == 'HighMachCompressible')
        self.form.checkBoxReacting.setChecked(self.obj.Flow == 'Reacting')

        # Turbulence
        if self.obj.Turbulence == 'Inviscid':
            self.form.viscousCheckBox.setChecked(False)
            self.form.radioButtonLaminar.toggle()
        if self.obj.Turbulence == 'Laminar':
            self.form.viscousCheckBox.setChecked(True)
            self.form.radioButtonLaminar.toggle()
        elif self.obj.Turbulence == 'RANS':
            self.form.viscousCheckBox.setChecked(True)
            self.form.radioButtonRANS.toggle()
        elif self.obj.Turbulence == 'DES':
            self.form.viscousCheckBox.setChecked(True)
            self.form.radioButtonDES.toggle()
        elif self.obj.Turbulence == 'LES':
            self.form.viscousCheckBox.setChecked(True)
            self.form.radioButtonLES.toggle()

        # Gravity
        setQuantity(self.form.gx, self.obj.gx)
        setQuantity(self.form.gy, self.obj.gy)
        setQuantity(self.form.gz, self.obj.gz)

        # SRF model
        self.form.srfCheckBox.setChecked(self.obj.SRFModelEnabled)

        setQuantity(self.form.inputSRFCoRx, Units.Quantity(self.obj.SRFModelCoR.x, Units.Length))
        setQuantity(self.form.inputSRFCoRy, Units.Quantity(self.obj.SRFModelCoR.y, Units.Length))
        setQuantity(self.form.inputSRFCoRz, Units.Quantity(self.obj.SRFModelCoR.z, Units.Length))

        setQuantity(self.form.inputSRFAxisx, self.obj.SRFModelAxis.x)
        setQuantity(self.form.inputSRFAxisy, self.obj.SRFModelAxis.y)
        setQuantity(self.form.inputSRFAxisz, self.obj.SRFModelAxis.z)

        setQuantity(self.form.inputSRFRPM, self.obj.SRFModelRPM)

    def applySolver(self):
        form = self.form
        name = form.solverComboBox.currentData()
        preset = SolverSelection.PRESETS[name]
        self._applyingSolver = True
        if not preset and form.radioButtonDriftFlux.isChecked():
            # Automatic uses the portable transient drift-flux setup.
            form.radioButtonTransient.setChecked(True)
        if preset:
            if preset.time:
                getattr(form, 'radioButton' + preset.time).setChecked(True)
            phase = 'SinglePhase' if preset.phase == 'Single' else preset.phase
            getattr(form, 'radioButton' + phase).setChecked(True)
            form.checkBoxReacting.setChecked(preset.flow == 'Reacting')
            form.checkBoxIsothermal.setChecked(preset.flow == 'Isothermal')
            form.checkBoxHighMach.setChecked(preset.flow == 'HighMachCompressible')
            form.srfCheckBox.setChecked(name == 'SRFSimpleFoam')
            if name == 'MPPICFoam':
                form.viscousCheckBox.setChecked(True)
                form.radioButtonLaminar.setChecked(True)
        hint = preset.hint if preset else 'FOAM-Plus selects the solver from your physics and analysis objects.'
        directory = CfdTools.getFoamDir(name)
        issue = SolverSelection.installationIssue(name, directory)
        if issue:
            hint = (hint + ' ' + issue).strip()
        elif directory:
            hint = (hint + "\nOpenFOAM directory: " + directory).strip()
        self.solverHint = hint
        form.solverHint.setText(hint)
        form.solverHint.setVisible(bool(hint))
        self._applyingSolver = False
        self.updateUI()

    def updateUI(self):
        if self._applyingSolver:
            return
        form = self.form
        name = form.solverComboBox.currentData()
        preset = SolverSelection.PRESETS[name]
        form.radioButtonSinglePhase.setEnabled(True)
        form.radioButtonTransient.setEnabled(True)
        form.radioButtonLaminar.setEnabled(True)
        form.radioButtonRANS.setEnabled(True)
        form.checkBoxReacting.setEnabled(True)
        self.form.TimeFrame.setVisible(True)
        self.form.FlowFrame.setVisible(True)
        self.form.turbulenceFrame.setVisible(True)

        reacting = self.form.checkBoxReacting.isChecked()
        if reacting:
            self.form.radioButtonTransient.setChecked(True)
            self.form.radioButtonSinglePhase.setChecked(True)
            self.form.checkBoxIsothermal.setChecked(False)
            self.form.checkBoxHighMach.setChecked(False)
            self.form.viscousCheckBox.setChecked(True)
        self.form.radioButtonSteady.setEnabled(not reacting)
        self.form.radioButtonMultiRegion.setEnabled(not reacting)

        multi_region = self.form.radioButtonMultiRegion.isChecked()

        # Steady / transient
        transient = self.form.radioButtonTransient.isChecked()
        self.form.radioButtonFreeSurface.setEnabled(transient and not multi_region and not reacting)
        foundation_drift = name == 'incompressibleDriftFlux'
        self.form.radioButtonDriftFlux.setEnabled((transient or foundation_drift) and not multi_region and not reacting)
        drift = self.form.radioButtonDriftFlux.isChecked()
        self.form.driftSettings.setVisible(drift)
        two_phase = self.form.radioButtonFreeSurface.isChecked() or drift
        advanced_turbulence = transient and not multi_region and not drift
        if not advanced_turbulence:
            if self.form.radioButtonDES.isChecked() or self.form.radioButtonLES.isChecked():
                self.form.radioButtonRANS.toggle()
        self.form.radioButtonDES.setEnabled(advanced_turbulence)
        self.form.radioButtonLES.setEnabled(advanced_turbulence)
        if not transient and two_phase and not foundation_drift:
            self.form.radioButtonSinglePhase.toggle()

        # Multi-region forces NonIsothermal flow and disables flow override controls
        if multi_region:
            self.form.checkBoxIsothermal.setChecked(False)
            self.form.checkBoxIsothermal.setEnabled(False)
            self.form.checkBoxHighMach.setChecked(False)
            self.form.checkBoxHighMach.setEnabled(False)

        if drift:
            self.form.viscousCheckBox.setChecked(True)
        self.form.viscousCheckBox.setEnabled(not reacting and not drift)
        # Gravity
        self.form.gravityFrame.setEnabled(
            two_phase or multi_region or
            (not self.form.checkBoxIsothermal.isChecked() and not self.form.checkBoxHighMach.isChecked()))

        # SRF model
        srf_capable = (self.form.radioButtonSteady.isChecked() and self.form.checkBoxIsothermal.isChecked()
                       and not multi_region)
        srf_should_be_unchecked = ((not self.form.checkBoxIsothermal.isChecked())
                                   or self.form.radioButtonTransient.isChecked()
                                   or two_phase
                                   or multi_region)
        self.form.srfCheckBox.setEnabled(srf_capable)
        if srf_should_be_unchecked:
            self.form.srfCheckBox.setChecked(False)
        self.form.srfFrame.setEnabled(self.form.srfCheckBox.isChecked())

        # Free surface forces isothermal (only when not multi-region)
        if two_phase:
            self.form.checkBoxIsothermal.setChecked(True)
            self.form.checkBoxIsothermal.setEnabled(False)
        elif not multi_region:
            self.form.checkBoxIsothermal.setEnabled(not reacting)

        # High Mach capability (only when not multi-region)
        if not multi_region:
            self.form.checkBoxHighMach.setEnabled(not reacting and not self.form.checkBoxIsothermal.isChecked())
            if self.form.checkBoxIsothermal.isChecked():
                self.form.checkBoxHighMach.setChecked(False)

        # Viscous 
        if self.form.viscousCheckBox.isChecked():
            self.form.turbulenceFrame.setVisible(True)
            # RANS
            if self.form.radioButtonRANS.isChecked():
                self.form.turbulenceComboBox.clear()
                models = ["kEpsilon"] if drift else RANS_MODELS
                self.form.turbulenceComboBox.addItems(models)
                ti = CfdTools.indexOrDefault(models, self.obj.TurbulenceModel, 0)
                self.form.turbulenceComboBox.setCurrentIndex(ti)
                self.form.turbulenceModelFrame.setVisible(True)
            #DES
            elif self.form.radioButtonDES.isChecked():
                self.form.turbulenceComboBox.clear()
                self.form.turbulenceComboBox.addItems(DES_MODELS)
                ti = CfdTools.indexOrDefault(DES_MODELS, self.obj.TurbulenceModel, 0)
                self.form.turbulenceComboBox.setCurrentIndex(ti)
                self.form.turbulenceModelFrame.setVisible(True)
            # LES
            elif self.form.radioButtonLES.isChecked():
                self.form.turbulenceComboBox.clear()
                self.form.turbulenceComboBox.addItems(LES_MODELS)
                ti = CfdTools.indexOrDefault(LES_MODELS, self.obj.TurbulenceModel, 0)
                self.form.turbulenceComboBox.setCurrentIndex(ti)
                self.form.turbulenceModelFrame.setVisible(True)
            else:
                self.form.turbulenceModelFrame.setVisible(False)
                self.form.turbulenceComboBox.clear()
        else:
            self.form.turbulenceFrame.setVisible(False)
            self.form.turbulenceModelFrame.setVisible(False)

        if preset:
            for control in (form.radioButtonSinglePhase, form.radioButtonFreeSurface,
                            form.radioButtonMultiRegion, form.radioButtonDriftFlux):
                control.setEnabled(control.isChecked())
            if preset.time:
                form.radioButtonSteady.setEnabled(preset.time == 'Steady')
                form.radioButtonTransient.setEnabled(preset.time == 'Transient')
            for control in (form.checkBoxIsothermal, form.checkBoxHighMach,
                            form.checkBoxReacting, form.srfCheckBox):
                control.setEnabled(False)
            if name == 'MPPICFoam':
                form.viscousCheckBox.setEnabled(False)
                form.radioButtonRANS.setEnabled(False)
                form.radioButtonDES.setEnabled(False)
                form.radioButtonLES.setEnabled(False)

    def accept(self):
        choice = self.form.solverComboBox.currentData()
        analysis = CfdTools.getParentAnalysisObject(self.obj)
        doc = FreeCADGui.getDocument(self.obj.Document)
        doc.resetEdit()
        storeIfChanged(self.obj, 'SolverChoice', choice)
        if analysis and choice != 'Automatic':
            particles = CfdMppic.getMppicObject(analysis)
            if choice == 'MPPICFoam' and particles is None:
                particles = CfdMppic.makeCfdMppic(analysis)
            target = particles if particles is not None else CfdTools.getSolver(analysis)
            if hasattr(target, 'MppicEnabled'):
                storeIfChanged(target, 'MppicEnabled', choice == 'MPPICFoam')

        if self.form.radioButtonSteady.isChecked():
            storeIfChanged(self.obj, 'Time', 'Steady')
        elif self.form.radioButtonTransient.isChecked():
            storeIfChanged(self.obj, 'Time', 'Transient')

        if self.form.radioButtonSinglePhase.isChecked():
            storeIfChanged(self.obj, 'Phase', 'Single')
        elif self.form.radioButtonDriftFlux.isChecked():
            storeIfChanged(self.obj, 'Phase', 'DriftFlux')
            if analysis:
                CfdDriftFlux.makeCfdDriftFlux(analysis)
        elif self.form.radioButtonFreeSurface.isChecked():
            storeIfChanged(self.obj, 'Phase', 'FreeSurface')
        elif self.form.radioButtonMultiRegion.isChecked():
            storeIfChanged(self.obj, 'Phase', 'MultiRegion')

        if self.form.checkBoxReacting.isChecked():
            storeIfChanged(self.obj, 'Flow', 'Reacting')
        elif self.form.checkBoxIsothermal.isChecked():
            storeIfChanged(self.obj, 'Flow', 'Isothermal')
        elif not self.form.checkBoxIsothermal.isChecked():
            if self.form.checkBoxHighMach.isChecked():
                storeIfChanged(self.obj, 'Flow', 'HighMachCompressible')
            else:
                storeIfChanged(self.obj, 'Flow', 'NonIsothermal')

        if self.form.viscousCheckBox.isChecked():
            if self.form.radioButtonLaminar.isChecked():
                storeIfChanged(self.obj, 'Turbulence', 'Laminar')
            else:
                if self.form.radioButtonRANS.isChecked():
                    storeIfChanged(self.obj, 'Turbulence', 'RANS')
                elif self.form.radioButtonDES.isChecked():
                    storeIfChanged(self.obj, 'Turbulence', 'DES')
                elif self.form.radioButtonLES.isChecked():
                    storeIfChanged(self.obj, 'Turbulence', 'LES')
                storeIfChanged(self.obj, 'TurbulenceModel', self.form.turbulenceComboBox.currentText())
        else:
            storeIfChanged(self.obj, 'Turbulence', 'Inviscid')

        storeIfChanged(self.obj, 'gx', getQuantity(self.form.gx))
        storeIfChanged(self.obj, 'gy', getQuantity(self.form.gy))
        storeIfChanged(self.obj, 'gz', getQuantity(self.form.gz))

        storeIfChanged(self.obj, 'SRFModelEnabled', self.form.srfCheckBox.isChecked())
        if self.form.srfCheckBox.isChecked():
            storeIfChanged(self.obj, 'SRFModelRPM', self.form.inputSRFRPM.text())
            centre_of_rotation = FreeCAD.Vector(
                self.form.inputSRFCoRx.property("quantity").Value,
                self.form.inputSRFCoRy.property("quantity").Value,
                self.form.inputSRFCoRz.property("quantity").Value)
            storeIfChanged(self.obj, 'SRFModelCoR', centre_of_rotation)
            model_axis = FreeCAD.Vector(
                self.form.inputSRFAxisx.property("quantity").Value,
                self.form.inputSRFAxisy.property("quantity").Value,
                self.form.inputSRFAxisz.property("quantity").Value)
            storeIfChanged(self.obj, 'SRFModelAxis', model_axis)

    def reject(self):
        doc = FreeCADGui.getDocument(self.obj.Document)
        doc.resetEdit()

    def closing(self):
        self.preview.close()
