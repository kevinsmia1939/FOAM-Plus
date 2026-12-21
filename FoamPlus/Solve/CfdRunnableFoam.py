# SPDX-License-Identifier: LGPL-3.0-or-later
# SPDX-FileCopyrightText: © 2015 Qingfeng Xia <qingfeng.xia@eng.ox.ac.uk>
# SPDX-FileCopyrightText: © 2017 Alfred Bogaers (CSIR) <abogaers@csir.co.za>
# SPDX-FileCopyrightText: © 2017 Oliver Oxtoby (CSIR) <ooxtoby@csir.co.za>
# SPDX-FileCopyrightText: © 2017 Johan Heyns (CSIR) <jheyns@csir.co.za>
# SPDX-FileCopyrightText: © 2022 Jonathan Bergh <bergh.jonathan@gmail.com>
# SPDX-FileCopyrightText: © 2019 Oliver Oxtoby <oliveroxtoby@gmail.com>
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

from __future__ import print_function

import os
import FreeCAD
from FreeCAD import Units
from FoamPlus import CfdTools
from FoamPlus import CfdAnalysis
from PySide.QtCore import QObject, Signal
from collections import OrderedDict

from FoamPlus.CfdTimePlot import TimePlot
from FoamPlus.Solve.Residuals import ResidualHistory, savedResiduals


class CfdRunnable(QObject, object):

    def __init__(self, analysis=None, solver=None):
        super(CfdRunnable, self).__init__()

        if analysis and isinstance(analysis.Proxy, CfdAnalysis.CfdAnalysis):
            self.analysis = analysis
        else:
            if FreeCAD.GuiUp:
                self.analysis = CfdTools.getActiveAnalysis()

        self.solver = None
        if solver:
            self.solver = solver
        else:
            if analysis:
                self.solver = CfdTools.getSolver(self.analysis)
            if not self.solver:
                FreeCAD.Console.printMessage("Solver object is missing from Analysis Object")

        if self.analysis:
            self.results_present = False
            self.result_object = None
        else:
            raise Exception('No active analysis found')


class CfdRunnableFoam(CfdRunnable):
    update_residual_signal = Signal(list, list, list, list)

    def __init__(self, analysis=None, solver=None):
        super(CfdRunnableFoam, self).__init__(analysis, solver)

        self.forces = {}
        self.force_coeffs = {}
        self.probes = {}
        self.postproc_readers = []

        self.constructReportingFunctionPlotters()

        self.initResiduals()
        self.initMonitors()

    def constructReportingFunctionPlotters(self):
        reporting_functions = CfdTools.getReportingFunctionsGroup(CfdTools.getActiveAnalysis())
        if reporting_functions is not None:
            for rf in reporting_functions:
                if rf.ReportingFunctionType == "Force":
                    self.forces[rf.Label] = {}
                    if rf.Label not in self.solver.Proxy.forces_plotters:
                        self.solver.Proxy.forces_plotters[rf.Label] = \
                            TimePlot(title=rf.Label, y_label="Force [N]", is_log=False)
                elif rf.ReportingFunctionType == "ForceCoefficients":
                    self.force_coeffs[rf.Label] = {}
                    if rf.Label not in self.solver.Proxy.force_coeffs_plotters:
                        self.solver.Proxy.force_coeffs_plotters[rf.Label] = \
                            TimePlot(title=rf.Label, y_label="Coefficient", is_log=False)
                elif rf.ReportingFunctionType == 'Probes':
                    self.probes[rf.Label] = {
                        'field': rf.SampleFieldName, 
                        'points': [rf.ProbePosition]}
                    if rf.Label not in self.solver.Proxy.probes_plotters:
                        self.solver.Proxy.probes_plotters[rf.Label] = \
                            TimePlot(title=rf.Label, y_label=rf.SampleFieldName, is_log=False)
                    else:
                        self.solver.Proxy.probes_plotters[rf.Label].y_label = rf.SampleFieldName

    def initResiduals(self):
        self.residuals = ResidualHistory()
        self.solver.Proxy.residual_plotter.reInitialise(self.analysis)

    def initMonitors(self):
        working_dir = CfdTools.getOutputPath(self.analysis)
        case_name = self.solver.InputCaseName
        solver_dir = os.path.abspath(os.path.join(working_dir, case_name))
        self.postproc_readers = []

        for fn in self.forces:
            # OpenCFD
            file_name = os.path.join(solver_dir, 'postProcessing', fn, '0', 'force.dat')
            legends = ["$F_X$ (pressure)", "$F_Y$ (pressure)", "$F_Z$ (pressure)", 
                       "$F_X$ (viscous)", "$F_Y$ (viscous)", "$F_Z$ (viscous)"]
            self.postproc_readers += [PostProcessingReader(
                file_name, [4, 5, 6, 7, 8, 9], legends, self.solver.Proxy.forces_plotters[fn])]
            # Foundation
            file_name = os.path.join(solver_dir, 'postProcessing', fn, '0', 'forces.dat')
            legends = ["$F${} (pressure)", "$F${} (viscous)"]
            self.postproc_readers += [PostProcessingReader(
                file_name, [1, 2], legends, self.solver.Proxy.forces_plotters[fn])]
            self.solver.Proxy.forces_plotters[fn].reInitialise(self.analysis)

        for fcn in self.force_coeffs:
            legends = ["$C_D$", "$C_L$"]
            # OpenCFD
            file_name = os.path.join(solver_dir, 'postProcessing', fcn, '0', 'coefficient.dat')
            self.postproc_readers += [PostProcessingReader(
                file_name, [1, 4], legends, self.solver.Proxy.force_coeffs_plotters[fcn])]
            # Foundation
            file_name = os.path.join(solver_dir, 'postProcessing', fcn, '0', 'forceCoeffs.dat')
            self.postproc_readers += [PostProcessingReader(
                file_name, [2, 3], legends, self.solver.Proxy.force_coeffs_plotters[fcn])]
            self.solver.Proxy.force_coeffs_plotters[fcn].reInitialise(self.analysis)

        for pn in self.probes:
            p = self.probes[pn]
            file_name = os.path.join(solver_dir, 'postProcessing', pn, '0', p['field'])
            legends = []
            for pi in p['points']:
                points_str = '({}, {}, {}) m'.format(
                    *(Units.Quantity(pij, Units.Length).getValueAs('m') for pij in (pi.x, pi.y, pi.z)))
                legends.append('{}{{}} @ '.format(p['field']) + points_str)
            self.postproc_readers += [PostProcessingReader(
                file_name, range(1, len(p['points'])+1), legends, self.solver.Proxy.probes_plotters[pn])]
            self.solver.Proxy.probes_plotters[pn].reInitialise(self.analysis)


    def getSolverCmd(self, case_dir, resume=False):
        self.initResiduals()
        self.initMonitors()

        # Allrun sources the environment written for this analysis.
        with CfdTools.useFoamDirectory(CfdTools.getFoamDir(CfdTools.foamSolver(self.analysis))):
            runtime = CfdTools.getFoamRuntime()
            script = 'Allrun.bat' if runtime == "MinGW" or runtime.startswith('BlueCFD') else './Allrun'
            if resume:
                script = 'Allrun.bat -Resume' if script == 'Allrun.bat' else 'bash Allrun resume'
            return CfdTools.makeRunCommand(script, case_dir, source_env=False)

    def processResidualOutput(self, text):
        if self.residuals.read(text.splitlines()):
            self.updateResidualPlot()

    def updateResidualPlot(self):
        history = self.residuals
        self.solver.Proxy.residual_plotter.updateValues(
            history.times, history.values, series_times=history.series_times)

    def loadResidualLog(self, case):
        history = savedResiduals(case)
        if history is not None:
            self.residuals = history
            self.updateResidualPlot()

    def processOutput(self, text):
        self.processResidualOutput(text)

        # postProcessing readers
        for r in self.postproc_readers:
            r.read()

    def solverFinished(self):
        for r in self.postproc_readers:
            r.end()


class PostProcessingReader:
    def __init__(self, file_name, column_numbers, legends, plotter):
        self.file_name = file_name
        self.file = None
        self.time = []
        self.column_numbers = column_numbers
        self.column_legends = legends
        self.legends = []
        self.values = []
        self.plotter = plotter

    def read(self):
        if self.file is None:
            try:
                self.file = open(self.file_name)
            except OSError:
                pass
        if self.file:
            ntimes = len(self.time)
            
            for l in self.file.readlines():
                l = l.strip()
                if len(l) and not l.startswith('#'):
                    s = l.split()
                    self.time.append(float(s[0]))
                    
                    col_num = 1
                    val_num = 0
                    output_num = 0
                    in_vector = False
                    for i in range(1, len(s)):
                        if s[i].startswith('('):
                            in_vector = True
                        v = s[i].lstrip('(').rstrip(')')
                        if v and col_num in self.column_numbers:
                            while len(self.values) < val_num+1:
                                if in_vector:
                                    self.legends.append(self.column_legends[output_num].format('$_x$'))
                                    self.legends.append(self.column_legends[output_num].format('$_y$'))
                                    self.legends.append(self.column_legends[output_num].format('$_z$'))
                                    self.values.append([])
                                    self.values.append([])
                                    self.values.append([])
                                else:
                                    self.legends.append(self.column_legends[output_num].format(''))
                                    self.values.append([])
                            self.values[val_num].append(float(v))
                            val_num += 1
                        if s[i].endswith(')'):
                            in_vector = False
                        if v and not in_vector:
                            if col_num in self.column_numbers:
                                output_num += 1
                            col_num += 1

            if len(self.time) > ntimes:
                self.plotter.updateValues(self.time, OrderedDict(
                    zip(self.legends, self.values)))

    def end(self):
        if self.file:
            self.file.close()
            self.file = None
