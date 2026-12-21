# SPDX-License-Identifier: LGPL-3.0-or-later
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from FoamPlus.Parallel import availableCpus
from FoamPlus.TemplateBuilder import TemplateBuilder


class ParallelDefaultsTests(unittest.TestCase):
    def test_affinity(self):
        with patch.object(os, 'sched_getaffinity', create=True, return_value={1, 3, 5}):
            self.assertEqual(availableCpus(), 3)

    def test_fallback(self):
        with patch.object(os, 'sched_getaffinity', create=True, side_effect=OSError), \
                patch.object(os, 'process_cpu_count', create=True, return_value=None):
            self.assertEqual(availableCpus(), 1)

    @unittest.skipUnless(shutil.which('bash'), 'Bash runtime required')
    def test_mpi_launch(self):
        builder = TemplateBuilder.__new__(TemplateBuilder)
        for name in ('case/Allrun', 'mesh/Allmesh'):
            source = (Path(__file__).resolve().parents[1] / 'Data/Templates' / name).read_text()
            function = source.split('runParallel()', 1)[1].split('\n}', 1)[0]
            for version, custom, expected in [('OpenRTE', '', '--use-hwthread-cpus'),
                                               ('Open MPI', '--bind-to core', '--bind-to core'),
                                               ('MPICH', '', '')]:
                with self.subTest(name=name, version=version):
                    settings = dict(hostFileRequired=False, MPIOptionsOMPI=custom)
                    builder.settings = dict(settings, system=settings)
                    body = builder.process(function, name, [])
                    script = f'''
mpiexec() {{
    if [[ $1 == --version ]]; then echo "{version}"; else echo "$@"; fi
}}
runParallel(){body}
}}
runParallel 12 true
'''
                    result = subprocess.run(['bash'], input=script, text=True, capture_output=True,
                                            check=True, cwd=self.tempdir)
                    self.assertTrue(result.stdout.startswith((expected + ' -np 12 ').lstrip()))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tempdir = tmp.name
