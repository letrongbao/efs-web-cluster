"""Failover checks against local HTTP servers and simulated target states."""
from pathlib import Path
import tempfile
import threading
import unittest

import app
from check_failover import check_state, read_all, request, sample


class FailoverTests(unittest.TestCase):
    def test_requires_stopped_a_and_healthy_b(self):
        ids = {'A': 'one', 'B': 'two'}
        states = {'one': 'stopped', 'two': 'running'}
        targets = {'one': 'unused', 'two': 'healthy'}
        check_state(ids, states, targets, True)
        for state, target in [(dict(states, one='stopping'), targets),
                              (states, dict(targets, two='unhealthy')),
                              (states, dict(targets, one='healthy')),
                              (states, {'two': 'healthy'})]:
            with self.assertRaises(ValueError):
                check_state(ids, state, target, True)
        with self.assertRaises(ValueError):
            check_state(ids, states, targets, False)

    def test_new_image_survives_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)

            def serve(name):
                srv = app.server(('127.0.0.1', 0), folder, name, folder.is_dir)
                self.addCleanup(srv.server_close)
                self.addCleanup(srv.shutdown)
                threading.Thread(target=srv.serve_forever, daemon=True).start()
                return 'http://127.0.0.1:%d' % srv.server_port

            b = serve('B')
            old = sample('stack', 'before')
            new = sample('stack', 'a-stopped')
            request(b, old, {'B'}, upload=True)
            read_all(b, old, {'B'})
            request(b, new, {'B'}, upload=True)
            self.assertEqual(len(list(folder.iterdir())), 2)
            read_all(b, new, {'B'})
            with self.assertRaisesRegex(RuntimeError, 'Missing hosts'):
                read_all(b, new, {'A', 'B'}, attempts=1)
            a = serve('A')
            for image in [old, new]:
                read_all(a, image, {'A'})
            with self.assertRaisesRegex(ValueError, 'Unexpected node'):
                request(a, new, {'B'})
            for path in folder.iterdir():
                path.write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'Read mismatch'):
                request(b, new, {'B'})


if __name__ == '__main__':
    unittest.main()
