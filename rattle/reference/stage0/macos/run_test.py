"""Exercise the macOS stage0 process supervisor with short-lived shell jobs."""

import os
from pathlib import Path
import signal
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

    def log(self):
        return (self.root / 'job.log').read_text()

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
        self.assertIn('stage outcome: job timed out', self.log())
        self.assertNotIn('unconfirmed', self.log())

    def test_swift_link_timeout(self):
        for tag in ('swift-link', 'video-link'):
            with self.subTest(tag=tag):
                with self.assertRaisesRegex(RuntimeError, tag + ' timed out'):
                    pipeline.run(self.root, tag, ['/bin/sleep', '3'], timeout=0.8, drain=True)
                self.assertEqual((self.root / (tag + '.exit')).read_text(), '-9\n')
                log = (self.root / (tag + '.log')).read_text()
                warning = 'Swift link timed out; cross-group cleanup unconfirmed'
                self.assertLess(log.index('timeout deadline reached'), log.index(warning))
                self.assertLess(log.index(warning), log.index('stage outcome: ' + tag + ' timed out'))
                self.assertNotIn('SIGTERM', log)
                self.assertNotIn('SIGINT', log)

    def test_swift_link_success(self):
        self.assertEqual(self.job('sleep 0.6; echo done', timeout=1.5, drain=True), 'done')
        self.assertNotIn('unconfirmed', self.log())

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
        self.assertIn('sampled peak KiB 4194304 ', self.log())
        self.assertNotIn('stage outcome:', self.log())

    def test_over_limit(self):
        with self.mock_rss(4 * 1024**2 + 1), self.assertRaisesRegex(RuntimeError, 'job exceeded 4 GiB RSS'):
            self.job('sleep 3 & echo $!; wait')
        self.check_cleanup(-9)
        self.assertIn('stage outcome: job exceeded 4 GiB RSS', self.log())

    def stop_during(self, module, name):
        original = getattr(module, name)

        def interrupt(*args):
            signal.raise_signal(signal.SIGTERM)
            return original(*args)

        previous = signal.signal(signal.SIGTERM, pipeline.request_stop)
        self.addCleanup(signal.signal, signal.SIGTERM, previous)
        self.addCleanup(setattr, pipeline, 'stop_requested', pipeline.stop_requested)
        self.addCleanup(setattr, pipeline, 'stop_time', pipeline.stop_time)
        return patch.object(module, name, interrupt)

    def test_external_stop(self):
        with self.stop_during(pipeline, 'watch_exit'), self.assertRaises(SystemExit) as stop:
            self.job('sleep 3 & echo $!; wait')
        self.assertEqual(stop.exception.code, 143)
        self.check_cleanup(-9)
        self.assertIn('stage outcome: external stop (SIGTERM)', self.log())

    def test_timeout_while_draining(self):
        with self.stop_during(pipeline, 'watch_exit'), self.assertRaisesRegex(RuntimeError, 'job timed out'):
            self.job("trap '' INT; sleep 3 & echo $!; wait", timeout=0.8, drain=True)
        self.check_cleanup(-9)
        log = self.log()
        self.assertLess(log.index('SIGTERM requested'), log.index('stage outcome: job timed out'))
        self.assertIn('cross-group cleanup unconfirmed', log)

    def test_driver_interrupt(self):
        with self.stop_during(pipeline, 'watch_exit'), self.assertRaises(SystemExit) as stop:
            self.job("trap 'exit 42' INT; sleep 3 & echo $!; wait", drain=True)
        self.assertEqual(stop.exception.code, 143)
        self.check_cleanup(42)
        log = self.log()
        self.assertLess(log.index('SIGTERM requested'), log.index('sent SIGINT'))
        self.assertLess(log.index('sent SIGINT'), log.index('stage outcome: child exited with status 42'))
        self.assertNotIn('unconfirmed', log)

    def test_unresponsive_driver(self):
        with self.stop_during(pipeline, 'watch_exit'), self.assertRaises(SystemExit) as stop:
            self.job("trap '' INT; sleep 4 & echo $!; wait", drain=True)
        self.assertEqual(stop.exception.code, 143)
        self.check_cleanup(-9)
        log = self.log()
        self.assertEqual(log.count('sent SIGINT'), 1)
        self.assertIn('Swift driver wait timed out; cross-group cleanup unconfirmed', log)
        self.assertNotIn('Swift link timed out', log)
        self.assertIn('stage outcome: external stop (SIGTERM)', log)

    def test_stop_with_successful_drain(self):
        with self.stop_during(pipeline, 'watch_exit'), self.assertRaises(SystemExit) as stop:
            self.job('sleep 0.1', drain=True)
        self.assertEqual(stop.exception.code, 143)
        self.assertEqual((self.root / 'job.exit').read_text(), '0\n')
        log = self.log()
        self.assertLess(log.index('SIGTERM requested'), log.index('stage outcome: child exited with status 0'))

    def test_stop_during_timeout_cleanup(self):
        with self.stop_during(os, 'killpg'), self.assertRaisesRegex(RuntimeError, 'job timed out'):
            self.job('sleep 3 & echo $!; wait', timeout=0.8)
        self.check_cleanup(-9)
        log = self.log()
        self.assertLess(log.index('stage outcome: job timed out'), log.index('SIGTERM requested'))

    def test_rss_sample_at_deadline(self):
        with self.mock_rss(4 * 1024**2 + 1), self.assertRaisesRegex(RuntimeError, 'job exceeded 4 GiB RSS'):
            self.job('sleep 3 & echo $!; wait', timeout=0.3)
        self.check_cleanup(-9)
        log = self.log()
        self.assertLess(log.index('timeout deadline reached'), log.index('stage outcome: job exceeded 4 GiB RSS'))


if __name__ == '__main__':
    unittest.main()
