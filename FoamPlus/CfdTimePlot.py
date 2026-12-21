# SPDX-License-Identifier: LGPL-3.0-or-later
# SPDX-FileCopyrightText: © 2017 Oliver Oxtoby (CSIR) <ooxtoby@csir.co.za>
# SPDX-FileCopyrightText: © 2017 Johan Heyns (CSIR) <jheyns@csir.co.za>
# SPDX-FileCopyrightText: © 2017 Alfred Bogaers (CSIR) <abogaers@csir.co.za>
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

import sys
import math
from PySide import QtCore
import FreeCAD

from PySide.QtCore import QT_TRANSLATE_NOOP

# If for any reason PyQt5 has been imported, we need to unload it temporarily
# to prevent matplotlib using the PyQt backend instead of PySide
if 'PyQt5.QtCore' in sys.modules:
    del sys.modules['PyQt5.QtCore']
    reload_PyQt5 = True
else:
    reload_PyQt5 = False

from FreeCAD.Plot import Plot  # Inbuilt plot module

if reload_PyQt5:
    import PyQt5.QtCore

from FreeCAD import Units
from FoamPlus import CfdTools

class TimePlot:
    def __init__(self, title, y_label, is_log):
        self.fig = None
        self.title = title
        self.is_logarithmic = is_log
        self.y_label = y_label

        self.updated = False
        self.times = []
        self.iterationStep = 1.0
        self.values = {}
        self.series_times = {}
        self.transient = False
        self.ax_lim = 0

        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)

    def __del__(self):
        if FreeCAD.GuiUp:
            self.refresh()

    def figureClosed(self):
        self.fig = None

    def updateValues(self, times, values, series_times=None):
        self.updated = True
        self.times = times
        self.values = values
        self.series_times = series_times or {}

    def reInitialise(self, analysis_obj):
        phys_model = CfdTools.getPhysicsModel(analysis_obj)
        drift = CfdTools.getModelOfType(analysis_obj, "CfdDriftFlux") or phys_model
        solver_obj = CfdTools.getSolver(analysis_obj)
        self.transient = (phys_model.Time == 'Transient')
        # SIMPLE drift-flux directories advance by the concentration step.
        self.iterationStep = 1.0
        if (not self.transient and getattr(phys_model, 'SolverChoice', '') == 'incompressibleDriftFlux'
                and drift.DriftSteadyMethod == 'SIMPLE' and solver_obj.DriftAlphaStep.Value > 0):
            self.iterationStep = solver_obj.DriftAlphaStep.getValueAs(Units.TimeSpan).Value
        self.updated = False
        self.times = []
        self.values = {}
        self.series_times = {}
        self.ax_lim = 100*solver_obj.TimeStep.getValueAs(Units.TimeSpan).Value if self.transient else 100

    def refresh(self):
        if self.updated and self.times:
            self.updated = False
            if self.fig is None:
                self.fig = Plot.figure(FreeCAD.ActiveDocument.Name + ' : ' + self.title)
                self.fig.destroyed.connect(self.figureClosed)
                self.plot_bounds = self.fig.axes.get_position().frozen()
            ax = self.fig.axes
            ax.cla()
            ax.set_title(self.title)
            time_unit = str(Units.Quantity(1, Units.TimeSpan)).split()[-1]
            ax.set_xlabel("Time [{}]".format(time_unit) if self.transient else "Iteration")
            ax.set_ylabel(self.y_label)

            for index, (name, values) in enumerate(self.values.items()):
                if not values:
                    continue
                times = self.series_times.get(name, self.times)
                x = times[:len(values)]
                if self.iterationStep != 1.0:
                    x = [float(t) / self.iterationStep for t in x]
                if self.is_logarithmic:
                    # Zero has no logarithm. Keep exact zeros in the history and
                    # leave a gap rather than drawing a fictitious residual.
                    y = [v if v > 0 else math.nan for v in values]
                    if not any(values):
                        name += ' (zero)'
                    style = ('-', '--', '-.', ':')[(index // 10) % 4]
                    ax.plot(x, y, label=name, linewidth=1, linestyle=style,
                            marker='.' if len(y) == 1 else None)
                else:
                    ax.plot(x, values, label=name, linewidth=1)

            ax.grid()
            if self.is_logarithmic:
                ax.set_yscale('log')
                # Include spikes above unity and the latest point in the scale.
                low, high = ax.get_ylim()
                ax.set_ylim(min(low, 0.01), max(high, 1))
                self.ax_lim = max(self.times[-1] / self.iterationStep * 1.05, 1e-12)
            else:
                self.ax_lim = max(self.ax_lim, self.times[-1] * 1.05)
            ax.set_xlim([0, self.ax_lim])

            if self.is_logarithmic:
                # Reserve room for region and species names outside the curves.
                bounds = self.plot_bounds
                rows = max(6, int(ax.bbox.height / (ax.figure.dpi * 0.19)))
                legend = ax.legend(loc='center left', bbox_to_anchor=(1, 0.5),
                                   ncol=max(1, math.ceil(len(self.values) / rows)),
                                   fontsize='small', columnspacing=0.8, handlelength=1.6)
                width = legend.get_window_extent().width / ax.figure.bbox.width
                ax.set_position([bounds.x0, bounds.y0, max(0.3, bounds.width - width), bounds.height])
            else:
                ax.legend(loc='lower left')
            self.fig.canvas.draw()
