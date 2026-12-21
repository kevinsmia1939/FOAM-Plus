# SPDX-License-Identifier: LGPL-3.0-or-later
# SPDX-FileCopyrightText: © 2014 Bernd Hahnebach <bernd@bimstatik.org>
# SPDX-FileCopyrightText: © 2016 Qingfeng Xia <iesensor.com>
# SPDX-FileCopyrightText: © 2017 Andrew Gill (CSIR) <agill@csir.co.za>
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

import sys


class FoamPlusWorkbench(Workbench):
    """FOAM-Plus workbench object"""

    def __init__(self):
        import os
        from FoamPlus import CfdTools
        from PySide import QtCore
        from FoamPlus.CfdPreferencePage import CfdPreferencePage

        translate = FreeCAD.Qt.translate
        translations_path = os.path.join(CfdTools.getModulePath(), "Translations")
        FreeCADGui.addLanguagePath(translations_path)
        FreeCADGui.updateLocale()

        icon_path = os.path.join(CfdTools.getModulePath(), "Gui", "Icons", "cfd.svg")
        self.__class__.Icon = icon_path
        self.__class__.MenuText = translate("Workbench", "FOAM-Plus")
        self.__class__.ToolTip = translate("Workbench", "FOAM-Plus workbench")

        icons_path = os.path.join(CfdTools.getModulePath(), "Gui", "Icons")
        QtCore.QDir.addSearchPath("icons", icons_path)
        FreeCADGui.addPreferencePage(CfdPreferencePage, "FOAM-Plus")

    def Initialize(self):
        from PySide.QtCore import QT_TRANSLATE_NOOP

        # Register the commands
        import FoamPlus.CfdAnalysis
        import FoamPlus.Mesh.CfdMesh
        import FoamPlus.Mesh.CfdMeshRefinement
        import FoamPlus.Solve.CfdPhysicsSelection
        import FoamPlus.Solve.CfdFluidMaterial
        import FoamPlus.Solve.CfdSolidMaterial
        import FoamPlus.Solve.CfdSolverFoam
        import FoamPlus.Solve.CfdInitialiseFlowField
        import FoamPlus.Solve.CfdFluidBoundary
        import FoamPlus.Solve.CfdRegionCoupledInterface
        import FoamPlus.Solve.CfdZone
        import FoamPlus.Mesh.CfdDynamicMeshRefinement
        import FoamPlus.PostProcess.CfdReportingFunction
        import FoamPlus.Solve.CfdScalarTransportFunction
        import FoamPlus.Solve.CfdMeanVelocityForce
        import FoamPlus.Solve.CfdRotorDisk
        import FoamPlus.Solve.CfdDriftFlux
        import FoamPlus.Solve.CfdMppic
        import FoamPlus.CfdOpenPreferencesPage
        import FoamPlus.CfdReloadWorkbench
        import FoamPlus.CfdTestCommands

        # Create backward compatible aliases for loading from file when modules have moved
        from FoamPlus import CfdAnalysis
        sys.modules['CfdAnalysis'] = CfdAnalysis
        from FoamPlus.Solve import CfdPhysicsSelection
        sys.modules['CfdPhysicsSelection'] = CfdPhysicsSelection
        from FoamPlus.Solve import CfdFluidMaterial
        sys.modules['CfdFluidMaterial'] = CfdFluidMaterial
        from FoamPlus.Solve import CfdInitialiseFlowField
        sys.modules['CfdInitialiseFlowField'] = CfdInitialiseFlowField
        from FoamPlus.Mesh import CfdMesh
        sys.modules['CfdMesh'] = CfdMesh
        from FoamPlus.Mesh import CfdMeshRefinement
        sys.modules['CfdMeshRefinement'] = CfdMeshRefinement
        from FoamPlus.Solve import CfdFluidBoundary
        sys.modules['CfdFluidBoundary'] = CfdFluidBoundary
        from FoamPlus.Solve import CfdRegionCoupledInterface
        sys.modules['CfdRegionCoupledInterface'] = CfdRegionCoupledInterface
        from FoamPlus.Solve import CfdZone
        sys.modules['CfdZone'] = CfdZone
        from FoamPlus.Solve import CfdSolverFoam
        sys.modules['CfdSolverFoam'] = CfdSolverFoam
        from FoamPlus.PostProcess import CfdReportingFunction
        sys.modules['core.functionobjects.reporting.CfdReportingFunctions'] = CfdReportingFunction
        sys.modules['CfdOF.PostProcess.CfdReportingFunctions'] = CfdReportingFunction
        from FoamPlus.Solve import CfdScalarTransportFunction
        sys.modules['core.functionobjects.scalartransport.CfdScalarTransportFunction'] = CfdScalarTransportFunction
        from FoamPlus.Mesh import CfdDynamicMeshRefinement
        sys.modules['core.mesh.dynamic.CfdDynamicMeshRefinement'] = CfdDynamicMeshRefinement
        sys.modules['core'] = FoamPlus

        # Commands for both menu and toolbar, or one or the other if a tuple
        # starting with 'M' or 'T'
        cmdlst = ['FoamPlus_Analysis',
                  'FoamPlus_MeshFromShape', 'FoamPlus_MeshRegion',
                  ('M', QT_TRANSLATE_NOOP("Workbench", "Dynamic mesh refinement"),
                   ['FoamPlus_DynamicMeshInterfaceRefinement','FoamPlus_DynamicMeshShockRefinement',]),
                  ('T', 'FoamPlus_GroupDynamicMeshRefinement',),
                  'FoamPlus_PhysicsModel', 'FoamPlus_FluidMaterial', 'FoamPlus_SolidMaterial',
                  'FoamPlus_FluidBoundary', 'FoamPlus_SolidBoundary', 'FoamPlus_RegionCoupledInterface',
                  'FoamPlus_InitialiseInternal',
                  'FoamPlus_InitialisationZone', 'FoamPlus_PorousZone', 'FoamPlus_MeanVelocityForce', 'FoamPlus_RotorDisk',
                  'FoamPlus_ReportingFunctions', 'FoamPlus_ScalarTransportFunctions',
                  'FoamPlus_MppicSetup', 'FoamPlus_DriftFluxSetup', 'FoamPlus_SolverControl',
                  ('M', 'FoamPlus_OpenPreferences',),
                  ('M', QT_TRANSLATE_NOOP("Workbench", "Development"),
                   ['FoamPlus_ReloadWorkbench', 'FoamPlus_RunTests', 'FoamPlus_UpdateTestData', 'FoamPlus_CleanTests']),
                  ]

        for cmd in cmdlst:
            if isinstance(cmd, tuple):
                if cmd[0] == 'T':
                    self.appendToolbar(QT_TRANSLATE_NOOP("Workbench", "FOAM-Plus"), [cmd[1]])
                else:
                    if len(cmd) == 2:
                        self.appendMenu(QT_TRANSLATE_NOOP("Workbench", "&FOAM-Plus"), [cmd[1]])
                    else:
                        self.appendMenu([QT_TRANSLATE_NOOP("Workbench", "&FOAM-Plus"), cmd[1]], cmd[2])
            else:
                self.appendMenu(QT_TRANSLATE_NOOP("Workbench", "&FOAM-Plus"), [cmd])
                self.appendToolbar(QT_TRANSLATE_NOOP("Workbench", "FOAM-Plus"), [cmd])

        from FoamPlus import CfdTools
        prefs = CfdTools.getPreferencesLocation()
        CfdTools.DockerContainer.usedocker = FreeCAD.ParamGet(prefs).GetBool("UseDocker", 0)

    def GetClassName(self):
        return "Gui::PythonWorkbench"

    def __del__(sef):
        from FoamPlus import CfdTools
        if CfdTools.docker_container is not None:
            CfdTools.docker_container.clean_container()
            print("Container stopped.")

import FoamPlus
FreeCADGui.addWorkbench(FoamPlusWorkbench())
FreeCAD.__unit_test__ += ["TestFoamPlus"]
