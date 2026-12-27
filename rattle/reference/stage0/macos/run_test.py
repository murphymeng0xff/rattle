"""Exercise the macOS stage0 process supervisor with short-lived shell jobs."""

import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test as pipeline


class RunTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def job(self, script, **kwargs):
        return pipeline.run(self.root, 'job', ['/bin/sh', '-c', script], **kwargs)

    def check_cleanup(self, status):
        self.assertEqual((self.root / 'job.exit').read_text(), f'{status}\n')
        child = int((self.root / 'job.out').read_text())
        time.sleep(0.15)
        with self.assertRaises(ProcessLookupError):
            os.getpgid(child)

    def test_parent_exits_first(self):
        self.job('sleep 3 & echo $!; exit 17', expected=17)
        self.check_cleanup(17)

    def test_timeout(self):
        with self.assertRaisesRegex(RuntimeError, 'job timed out'):
            self.job('sleep 3 & echo $!; wait', timeout=0.8)
        self.check_cleanup(-9)

    def mock_rss(self, kib):
        run = sp.run

        def sample(args, **kwargs):
            if args[0] == '/bin/ps':
                return sp.CompletedProcess(args, 0, stdout=str(kib).encode())
            return run(args, **kwargs)

        return patch.object(sp, 'run', sample)

    def test_wait_at_limit(self):
        with self.mock_rss(4 * 1024**2):
            self.assertEqual(self.job('sleep 1 & wait; echo done'), 'done')
        self.assertIn('sampled peak KiB 4194304 ', (self.root / 'job.log').read_text())

    def test_over_limit(self):
        with self.mock_rss(4 * 1024**2 + 1), self.assertRaisesRegex(RuntimeError, 'job exceeded 4 GiB RSS'):
            self.job('sleep 3 & echo $!; wait')
        self.check_cleanup(-9)


if __name__ == '__main__':
    unittest.main()
