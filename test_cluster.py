"""Local checks with two independent sockets and one temporary directory."""
import base64
import gzip
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import app
import build
from verify import verify

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')


class TestCluster(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.nodes = []
        self.urls = []
        for name in ('local-A', 'local-B'):
            srv = app.server(('127.0.0.1', 0), self.folder, name, self.folder.is_dir)
            self.nodes.append(srv)
            self.urls.append('http://127.0.0.1:%d' % srv.server_port)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.addCleanup(srv.server_close)
            self.addCleanup(srv.shutdown)

    def test_cross_read(self):
        verify(self.urls[0], self.urls[1], PNG)
        verify(self.urls[1], self.urls[0], PNG)
        self.assertEqual(len(list(self.folder.iterdir())), 1)

    def test_single_node_is_not_a_pass(self):
        with self.assertRaisesRegex(RuntimeError, 'Only one node'):
            verify(self.urls[0], self.urls[0], PNG, attempts=1)

    def test_rejects_invalid_requests(self):
        for path, data, code in [('/images', b'not a photo', 415),
                                 ('/images/../../app.py', None, 404)]:
            with self.assertRaises(urllib.error.HTTPError) as exc:
                urllib.request.urlopen(self.urls[0]+path, data=data, timeout=5)
            self.assertEqual(exc.exception.code, code)
        # Refuse an oversized Content-Length before the client starts sending bytes.
        req = urllib.request.Request(self.urls[0]+'/images', method='POST',
                                     headers={'Content-Length': str(app.MAX + 1)})
        with self.assertRaises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(exc.exception.code, 413)
        self.assertFalse(list(self.folder.iterdir()))

    def test_storage_unavailable(self):
        with urllib.request.urlopen(self.urls[0]+'/health') as resp:
            self.assertEqual(resp.status, 200)
        self.nodes[0].ready = lambda: False
        for path, data in [('/health', None), ('/images', PNG)]:
            with self.assertRaises(urllib.error.HTTPError) as exc:
                urllib.request.urlopen(self.urls[0]+path, data=data, timeout=5)
            self.assertEqual(exc.exception.code, 503)
        self.assertFalse(list(self.folder.iterdir()))

    def test_template_payload(self):
        script = build.init.replace('@@FS@@', 'fs-0123456789abcdef0')
        self.assertLess(len(script.encode()), 16384)
        encoded = script.split("echo '")[2].split("'")[0]
        self.assertEqual(gzip.decompress(base64.b64decode(encoded)),build.app)
        for zone in 'AB':
            node = build.resources['Web'+zone]
            self.assertEqual(node['DependsOn'], ['MountA','MountB'])
            self.assertEqual(node['Properties']['NetworkInterfaces'][0]['SubnetId'],
                             build.resources['Mount'+zone]['Properties']['SubnetId'])


if __name__ == '__main__':
    unittest.main()
