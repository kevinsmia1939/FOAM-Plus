# SPDX-License-Identifier: LGPL-3.0-or-later
from pathlib import Path
from types import SimpleNamespace
import unittest

from FoamPlus.Mesh import SnappyRefinement
from FoamPlus.TemplateBuilder import TemplateBuilder


class SnappyRefinementTests(unittest.TestCase):
    def setUp(self):
        self.obj = SimpleNamespace(
            GapLevelIncrement=2, RefinementDistances=[2, 8], DistanceLevels=[3, 1],
            WakeRefinement=True, WakeDirection=(0, 3, -4), WakeLevel=2,
            WakeLength=SimpleNamespace(Value=50), WakeRadius=SimpleNamespace(Value=8))
        self.builder = TemplateBuilder.__new__(TemplateBuilder)
        self.builder.template_path = Path(__file__).resolve().parents[1] / 'Data/Templates/mesh'
        self.region = dict(RefinementThickness=0.005, RefinementLevel=1, MaxRefinementLevel=2,
                           EdgeRefinementLevel=2, Baffle=False)
        self.snappy = dict(ResolveFeatureAngle=30, MeshRegions={'part': self.region}, ShapePatchNames=('side',),
                           InternalRefinementRegionsPresent=False, MovingMeshRegionsPresent=False,
                           BoundaryLayerPresent=False, ImplicitEdgeDetection=True, CellsBetweenLevels=2,
                           EdgeRefinementLevel=0, PointInMesh=dict(x=1, y=2, z=3))
        self.builder.settings = dict(Name='test', MeshUtility='snappyHexMesh',
                                     MeshRegionPresent=True, SnappySettings=self.snappy)

    def render(self):
        return self.builder.buildFile('system/snappyHexMeshDict', [])

    def test_legacy_and_disabled(self):
        original = self.render()
        self.assertIn('resolveFeatureAngle 30;', original)
        self.assertIn('levels ((0.005 1));', original)
        self.assertNotIn('gapLevelIncrement', original)
        self.assertNotIn('searchableCylinder', original)
        self.obj.GapLevelIncrement = 0
        self.obj.RefinementDistances = []
        self.obj.DistanceLevels = []
        self.obj.WakeRefinement = False
        self.region.update(SnappyRefinement.settings(self.obj, 0.001))
        self.snappy.update(HasSurfacePatches=False, HasWakes=False)
        self.assertEqual(self.render(), original)

    def test_combined(self):
        self.region.update(SnappyRefinement.settings(self.obj, 0.001))
        cylinder = SnappyRefinement.cylinder(self.obj, (10, 20, 40), 0.001)
        self.snappy.update(HasSurfacePatches=True, SurfacePatches={'side': dict(Level=1, MaxLevel=1, Increment=2)},
                           HasWakes=True, Wakes={'part_wake': cylinder})
        text = self.render()
        self.assertEqual(text.count('gapLevelIncrement 2;'), 2)
        self.assertIn('levels ((0.002 3) (0.008 1));', text)
        self.assertNotIn('levels ((0.005 1));', text)
        self.assertIn('point1 (0.01 0.02 0.04);', text)
        self.assertIn('point2 (0.01 0.05 0);', text)
        self.assertIn('radius 0.008;', text)
        self.assertIn('level 2;\n            levels ((1 2));', text)
        self.assertEqual(text.count('part_wake'), 2)

    def test_curvature(self):
        maximum = SnappyRefinement.maxLevel(1, 2, 2)
        self.assertEqual(maximum, 3)
        self.assertEqual(SnappyRefinement.maxLevel(1, 4, 2), 4)
        self.assertEqual(SnappyRefinement.maxLevel(1, 2, 0), 2)
        for extra in (-1, 11):
            with self.assertRaises(ValueError):
                SnappyRefinement.maxLevel(1, 1, extra)
        self.region['MaxRefinementLevel'] = maximum
        patch = dict(Level=1, MaxLevel=maximum, Increment=0)
        self.snappy.update(ResolveFeatureAngle=8.5, HasSurfacePatches=True, SurfacePatches={'side': patch})
        text = self.render()
        self.assertIn('resolveFeatureAngle 8.5;', text)
        self.assertEqual(text.count('level (1 3);'), 2)
        self.assertNotIn('gapLevelIncrement', text)
        self.assertIn('levels ((0.005 1));', text)

    def test_baffle(self):
        self.region['Baffle'] = True
        self.assertNotIn('mode distance;', self.render())
        self.region.update(SnappyRefinement.settings(self.obj, 0.001))
        self.assertIn('mode distance;', self.render())
        self.assertIn('faceType baffle;', self.render())

    def test_invalid_inputs(self):
        for name, value in [('GapLevelIncrement', -1), ('RefinementDistances', [0, 3]),
                            ('RefinementDistances', [3, 3]), ('DistanceLevels', [1]),
                            ('DistanceLevels', [1, 2]), ('WakeDirection', (0, 0, 0)),
                            ('WakeLength', SimpleNamespace(Value=0)), ('WakeLevel', 0)]:
            obj = SimpleNamespace(**vars(self.obj))
            setattr(obj, name, value)
            with self.subTest(name=name), self.assertRaises(ValueError):
                SnappyRefinement.settings(obj, 0.001)
