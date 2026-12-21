# SPDX-License-Identifier: LGPL-3.0-or-later
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from FoamPlus.Solve import SolverRestart
from FoamPlus.TemplateBuilder import TemplateBuilder


class RestartTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name)
        (self.case / 'system').mkdir()
        (self.case / '0').mkdir()
        self.control = self.case / 'system/controlDict'
        self.control.write_text('startFrom startTime;\nstopAt endTime; // keep\nrunTimeModifiable true;\n')
        self.script = self.case / 'Allrun'
        self.script.write_text('runCommand icoFoam\n')

    def save(self, name):
        folder = self.case / name
        folder.mkdir(parents=True)
        (folder / 'U').touch()

    def test_pause_resume(self):
        SolverRestart.configure(self.case, stopAt='writeNow')
        self.assertIn('stopAt writeNow; // keep', self.control.read_text())
        self.save('1e-3')
        self.save('0.02')
        self.assertEqual(SolverRestart.latest(self.case), '0.02')
        SolverRestart.configure(self.case, startFrom='latestTime', stopAt='endTime')
        self.assertIn('startFrom latestTime;\nstopAt endTime;', self.control.read_text())

    def test_refuse_unsafe_restart(self):
        with self.assertRaises(ValueError):
            SolverRestart.checkLauncher(self.case)
        with self.assertRaises(ValueError):
            SolverRestart.latest(self.case)
        self.control.write_text('stopAt endTime;\nrunTimeModifiable false;\n')
        with self.assertRaises(ValueError):
            SolverRestart.configure(self.case, stopAt='writeNow')
        self.assertIn('stopAt endTime;', self.control.read_text())

    def test_parallel_requires_matching_times(self):
        self.script.write_text('    runParallel $NPROC foamRun\n')
        (self.case / 'system/decomposeParDict').write_text('numberOfSubdomains 2;')
        self.save('processor0/2')
        self.save('processor1/1')
        with self.assertRaises(ValueError):
            SolverRestart.latest(self.case)
        self.save('processor1/2')
        self.assertEqual(SolverRestart.latest(self.case), '2')

    def test_reset_preserves_inputs(self):
        for name in ('0.1', 'processor0/2', 'postProcessing', 'constant', 'notes'):
            self.save(name)
        (self.case / 'log.icoFoam').touch()
        SolverRestart.reset(self.case)
        self.assertEqual({p.name for p in self.case.iterdir()}, {'0', 'constant', 'system', 'Allrun', 'notes'})

    @unittest.skipUnless(shutil.which('bash'), 'Bash runtime required')
    def test_resume_skips_preprocessing(self):
        source = (Path(__file__).resolve().parents[1] / 'Data/Templates/case/Allrun').read_text()
        builder = TemplateBuilder.__new__(TemplateBuilder)
        for parallel in (True, False):
            builder.settings = dict(solver=dict(SolverName='icoFoam', Parallel=parallel),
                                    system=dict(hostFileRequired=False, MPIOptionsOMPI=''),
                                    multiRegionEnabled=False, initialValues=dict(PotentialFlow=True))
            script = builder.process(source, 'Allrun', [])
            self.script.write_text(script)
            SolverRestart.checkLauncher(self.case)
            # Replace the external executables so an unexpected setup command fails.
            stubs = '''
runCommand() { echo "$@"; }
runParallel() { echo "$@"; }
foamDictionary() { echo 2; }
which() { return 1; }
'''
            self.script.write_text(script.replace('# Unset and source bashrc', stubs))
            result = subprocess.run(['bash', 'Allrun', 'resume'], cwd=self.case, env={'FOAMDIR': ''},
                                    text=True, capture_output=True, check=True)
            self.assertEqual(result.stdout.strip(), '2 icoFoam' if parallel else 'icoFoam')
