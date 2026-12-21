# SPDX-License-Identifier: LGPL-3.0-or-later
from pathlib import Path
from types import SimpleNamespace
import unittest

from FoamPlus.Solve import YPlus
from FoamPlus.TemplateBuilder import TemplateBuilder


class YPlusTests(unittest.TestCase):
    def test_control_dict(self):
        builder = TemplateBuilder.__new__(TemplateBuilder)
        builder.template_path = Path(__file__).resolve().parents[1] / 'Data/Templates/case'
        builder.settings = dict(solver=dict(SolverName='simpleFoam', WriteYPlus=False),
                                multiRegionEnabled=False, yPlusRegions={'yPlus': ''})
        self.assertNotIn('yPlus', builder.buildFile('system/controlDict', []))
        builder.settings['solver']['WriteYPlus'] = True
        text = builder.buildFile('system/controlDict', [])
        self.assertIn('type            yPlus;', text)
        self.assertIn('writeControl    writeTime;', text)
        self.assertNotIn('region          ', text)
        builder.settings.update(multiRegionEnabled=True, yPlusRegions={'yPlus_air': 'air', 'yPlus_oil': 'oil'})
        text = builder.buildFile('system/controlDict', [])
        self.assertEqual(text.count('type            yPlus;'), 2)
        for region in ('air', 'oil'):
            self.assertIn('region          ' + region + ';', text)

    def test_models(self):
        for turbulence in ('RANS', 'LES', 'DES', 'Laminar', 'Inviscid'):
            physics = SimpleNamespace(Phase='Single', Turbulence=turbulence)
            self.assertEqual(YPlus.supported(physics), turbulence in ('RANS', 'LES', 'DES'))
        self.assertFalse(YPlus.supported(SimpleNamespace(Phase='DriftFlux', Turbulence='RANS')))
