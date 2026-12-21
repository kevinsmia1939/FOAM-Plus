# SPDX-License-Identifier: LGPL-3.0-or-later
# SPDX-FileCopyrightText: © 2024 Oliver Oxtoby <oliveroxtoby@gmail.com>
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

import FreeCAD
import FreeCADGui
from FoamPlus import CfdTools
from PySide import QtCore
import TestFoamPlus
from TestFoamPlus import runCfdUnitTests, updateReferenceFiles, cleanCfdUnitTests

from PySide.QtCore import QT_TRANSLATE_NOOP


class CommandCfdRunTests:

    def __init__(self):
        pass

    def GetResources(self):
        return {'MenuText': QT_TRANSLATE_NOOP("FoamPlus_RunTests",
                                                     "Run FOAM-Plus tests"),
                'ToolTip': QT_TRANSLATE_NOOP("FoamPlus_RunTests",
                                                    "Run FOAM-Plus tests")}

    def IsActive(self):
        return True

    def Activated(self):
        runCfdUnitTests()


class CommandCfdUpdateTestData:

    def __init__(self):
        pass

    def GetResources(self):
        return {'MenuText': QT_TRANSLATE_NOOP("FoamPlus_UpdateTestData",
                                                     "Update test reference data"),
                'ToolTip': QT_TRANSLATE_NOOP("FoamPlus_UpdateTestData",
                                                    "Use latest test run as new reference data for tests")}

    def IsActive(self):
        return True

    def Activated(self):
        updateReferenceFiles()


class CommandCfdCleanTests:

    def __init__(self):
        pass

    def GetResources(self):
        return {'MenuText': QT_TRANSLATE_NOOP("FoamPlus_CleanTests",
                                                     "Clean FOAM-Plus tests"),
                'ToolTip': QT_TRANSLATE_NOOP("FoamPlus_CleanTests",
                                                    "Clean up temporary data created by FOAM-Plus unit tests")}

    def IsActive(self):
        return True

    def Activated(self):
        cleanCfdUnitTests()


if FreeCAD.GuiUp:
    CfdTools.registerCommand('RunTests', CommandCfdRunTests())
    CfdTools.registerCommand('UpdateTestData', CommandCfdUpdateTestData())
    CfdTools.registerCommand('CleanTests', CommandCfdCleanTests())
