# SPDX-License-Identifier: LGPL-3.0-or-later
"""Read initial equation residuals from live or saved OpenFOAM output."""

import math
from pathlib import Path
import re

from FoamPlus.Solve.SolverSelection import PRESETS


_NUMBER = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
_TIME = re.compile(rf'^Time\s*=\s*({_NUMBER})\s*s?\s*$')
_OUTER = re.compile(r'\b(?:PIMPLE|pseudoTime):\s*iteration\s+(\d+)', re.I)
_REGION = re.compile(r'^Solving for (?:fluid|solid) region\s+(\S+)')
_EQUATION = re.compile(
    rf'^(?:(?P<region>\S+?)\s+)?\S+:\s*Solving for\s+(?P<field>[^,\s]+),'
    rf'\s*Initial residual\s*=\s*(?P<value>{_NUMBER})(?=\s|,|$)')
_COUPLED = re.compile(
    rf'\bResidual:\s*\(?\s*({_NUMBER})\s+\(\s*({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})\s*\)\s+({_NUMBER})')
_RANK = re.compile(r'^\[\d+\]\s*')


class ResidualHistory:
    """One initial residual per field and outer iteration, including sparse solves."""

    def __init__(self):
        self.times = []
        self.values = {}
        self.series_times = {}
        self.region = ''
        self.previous = self.current = 0.0
        self.outer = 0
        self.seen = set()
        self.step_points = []

    def _record(self, field, value, region=''):
        name = f'{region} / {field}' if region else field
        if name in self.seen or not math.isfinite(value) or value < 0:
            return False
        self.seen.add(name)
        self.values.setdefault(name, []).append(value)
        times = self.series_times.setdefault(name, [])
        # Packing is solved at the time step, before the carrier iterations.
        if field.endswith(':alpha'):
            times.append(self.current)
        else:
            self.step_points.append((times, len(times), len(self.times) - self.step_start))
            times.append(self.times[-1])
        return True

    def read(self, lines):
        changed = False
        for line in lines:
            line = _RANK.sub('', line.strip())
            if line.startswith('Time'):
                match = _TIME.match(line)
                if match:
                    time = float(match[1])
                    if not math.isfinite(time) or time <= 0:
                        continue
                    self.previous, self.current = self.current, time
                    self.step_start = len(self.times)
                    self.times.append(time)
                    self.region = ''
                    self.outer = 0
                    self.step_points.clear()
                    self.seen.clear()
                continue
            if not self.times:
                continue
            if 'iteration' in line.lower():
                match = _OUTER.search(line)
                if match:
                    outer = int(match[1])
                    if outer > self.outer:
                        if self.outer:
                            self.times.append(self.current)
                            self.seen.clear()
                            # Redistribute only this step when a new corrector starts.
                            count = len(self.times) - self.step_start
                            dt = (self.current - self.previous) / count
                            for i in range(count):
                                self.times[self.step_start + i] = self.previous + dt * (i + 1)
                            for times, index, offset in self.step_points:
                                times[index] = self.times[self.step_start + offset - 1]
                            changed = True
                        self.outer = outer
                    continue
            if 'Solving for' in line:
                header = _REGION.match(line)
                if header:
                    self.region = header[1].rstrip(':')
                    continue
                match = _EQUATION.match(line)
                if match:
                    region = (match['region'] or self.region).rstrip(':')
                    changed |= self._record(match['field'], float(match['value']), region)
            elif 'Residual:' in line:
                match = _COUPLED.search(line)
                if match:
                    for field, value in zip(('rho', 'rhoUx', 'rhoUy', 'rhoUz', 'rhoE'), match.groups()):
                        changed |= self._record(field, float(value), self.region)
        return changed


def savedResiduals(case):
    """Read the latest solver log, excluding preprocessing and meshing utilities."""
    case = Path(case)
    names = {app for preset in PRESETS.values() if preset for app in preset.applications}
    names.update(('foamRun', 'foamMultiRun'))
    try:
        control = (case / 'system/controlDict').read_text(errors='replace')
    except OSError:
        pass
    else:
        match = re.search(r'^\s*application\s+(\w+)\s*;', control, re.M)
        if match and match[1] in names:
            names = {match[1]}
            if match[1].startswith('chtMultiRegion'):
                names.add('foamMultiRun')
            elif match[1] in ('simpleFoam', 'pimpleFoam', 'buoyantSimpleFoam', 'buoyantPimpleFoam',
                              'interFoam', 'multiphaseInterFoam', 'driftFluxFoam'):
                names.add('foamRun')
    logs = [case / ('log.' + name) for name in names]
    logs = [path for path in logs if path.is_file()]
    if logs:
        latest = max(logs, key=lambda path: path.stat().st_mtime_ns)
        history = ResidualHistory()
        with latest.open(encoding='utf-8', errors='replace') as stream:
            if history.read(stream):
                return history
