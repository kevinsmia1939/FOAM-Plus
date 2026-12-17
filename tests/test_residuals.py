# SPDX-License-Identifier: LGPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path

from FoamPlus.Solve.Residuals import ResidualHistory, savedResiduals
from FoamPlus.Solve.SolverSelection import PRESETS


def solve(field, value='1e-3'):
    return f'smoothSolver:  Solving for {field}, Initial residual = {value}, Final residual = 0, No Iterations 1'


class ResidualTests(unittest.TestCase):
    def test_sparse_outer_iterations(self):
        h = ResidualHistory()
        h.read([solve('pcorr'), 'Time = 0.02s', solve('kinematicCloud:alpha'), 'PIMPLE: iteration 1',
                solve('U.carrierx'), solve('p'), solve('p', '0')])
        self.assertTrue(h.read(['PIMPLE: iteration 2', solve('p'), solve('alpha.sand')]))
        h.read(['Time = 0.03', 'PIMPLE: iteration 1', solve('U.carrierx'), solve('k')])
        self.assertNotIn('pcorr', h.values)
        self.assertEqual(h.values['p'], [0.001, 0.001])
        self.assertEqual(h.series_times['U.carrierx'], [0.01, 0.03])
        self.assertEqual(h.series_times['alpha.sand'], [0.02])
        self.assertEqual(h.series_times['kinematicCloud:alpha'], [0.02])
        self.assertEqual(h.series_times['k'], [0.03])

    def test_regions_and_species(self):
        h = ResidualHistory()
        h.read(['Time = 1', 'Solving for fluid region hot', solve('CH4'), solve('h'),
                'Solving for solid region steel', solve('h'), 'Time = 2s',
                '[0] hot ' + solve('h'), 'steel ' + solve('h'), 'cold ' + solve('p_rgh')])
        self.assertEqual(h.series_times, {'hot / CH4': [1], 'hot / h': [1, 2],
                                          'steel / h': [1, 2], 'cold / p_rgh': [2]})

    def test_coupled_and_bad_output(self):
        h = ResidualHistory()
        h.read(['Time = 1', 'pseudoTime: iteration 1', 'GMRES: Initial Residual: 0.2 (0.1 0.3 0.5) 1.5',
                solve('broken', '1e'), solve('overflow', '1e500'), solve('epsilon', '0')])
        self.assertEqual(h.values, dict(rho=[.2], rhoUx=[.1], rhoUy=[.3], rhoUz=[.5], rhoE=[1.5], epsilon=[0]))

    def test_saved_solver_logs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'system').mkdir()
            (root / 'log.potentialFoam').write_text('Time = 1\n' + solve('Phi'))
            for name in {app for p in PRESETS.values() if p for app in p.applications} | {'foamRun', 'foamMultiRun'}:
                with self.subTest(name=name):
                    (root / 'system/controlDict').write_text(f'application {name};')
                    log = root / ('log.' + name)
                    log.write_text('Time = 1\n' + solve('T'))
                    self.assertEqual(savedResiduals(root).values, {'T': [0.001]})
                    log.unlink()
