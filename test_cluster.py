"""Local EC2 bootstrap checks and cross-host HTTP tests."""
import base64
import gzip
import os
import re
import subprocess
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


class TestBootstrap(unittest.TestCase):
    def setUp(self):
        data = build.resources['WebA']['Properties']['UserData']['Fn::Base64']['Fn::Sub']
        self.assertEqual(data, build.resources['WebB']['Properties']['UserData']['Fn::Base64']['Fn::Sub'])
        self.script = (data.replace('${Shared}', 'fs-0123456789abcdef0')
                       .replace('${AWS::Region}', 'us-east-1')
                       .replace('${AWS::URLSuffix}', 'amazonaws.com'))
        self.assertNotIn('${', self.script)

    def bootstrap(self, dns_ready=1, mounted=1, verified=1):
        # Exercise the rendered script up to user creation, with no host commands.
        setup = self.script.split('\nuseradd ', 1)[0].replace('/etc/fstab', '/dev/null')
        mocks = r"""
PATH=/nonexistent
dnf() { :; }
mkdir() { :; }
systemctl() { :; }
sleep() { echo "sleep $1"; }
lookups=0
mounts=0
timeout() {
    [[ "$*" == "5s getent ahostsv4 fs-0123456789abcdef0.efs.us-east-1.amazonaws.com" ]] || exit 90
    (( ++lookups >= dns_ready ))
}
mount() {
    [[ "$1" == /srv/efs && $lookups -ge $dns_ready ]] || exit 91
    echo "mount called"
    (( ++mounts >= mounted ))
}
mountpoint() { [[ "$*" == "-q /srv/efs" && $verified == 1 ]]; }
"""
        settings = f'dns_ready={dns_ready}\nmounted={mounted}\nverified={verified}\n'
        return subprocess.run([os.environ.get('TEST_BASH', 'bash'), '-s'],
                              input=settings + mocks + setup + '\n',
                              text=True, capture_output=True, timeout=10)

    def test_ready_immediately(self):
        result = self.bootstrap()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('sleep', result.stdout)
        self.assertEqual(result.stdout.count('mount called'), 1)

    def test_dns_and_mount_have_separate_retries(self):
        result = self.bootstrap(dns_ready=30, mounted=18)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('EFS DNS ready:', result.stdout)
        self.assertIn('EFS mounted:', result.stdout)
        self.assertEqual(result.stdout.count('mount called'), 18)

    def test_dns_timeout_skips_mount(self):
        result = self.bootstrap(dns_ready=31)
        self.assertEqual(result.returncode, 1)
        self.assertIn('EFS DNS timeout:', result.stderr)
        self.assertEqual(result.stdout.count('sleep 10'), 29)
        self.assertNotIn('mount called', result.stdout)

    def test_mount_failure_after_dns_ready(self):
        result = self.bootstrap(mounted=19)
        self.assertEqual(result.returncode, 1)
        self.assertIn('EFS mount failed:', result.stderr)
        self.assertEqual(result.stdout.count('mount called'), 18)

    def test_unverified_mount_stops_bootstrap(self):
        result = self.bootstrap(verified=0)
        self.assertEqual(result.returncode, 1)
        self.assertIn('EFS mount not verified:', result.stderr)
        self.assertEqual(result.stdout.count('mount called'), 1)
        self.assertNotIn('EFS mounted:', result.stdout)

    def test_template_payload(self):
        self.assertLess(len(self.script.encode()), 16384)
        self.assertIn('$fs_id:/ /srv/efs efs _netdev,tls,noresvport 0 0', self.script)
        encoded = re.search(r"echo '([^']+)' \| base64 -d", self.script).group(1)
        self.assertEqual(gzip.decompress(base64.b64decode(encoded)), build.app)
        for zone in 'AB':
            node = build.resources['Web'+zone]
            self.assertEqual(node['DependsOn'], ['MountA','MountB'])
            self.assertEqual(node['Properties']['NetworkInterfaces'][0]['SubnetId'],
                             build.resources['Mount'+zone]['Properties']['SubnetId'])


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


if __name__ == '__main__':
    unittest.main()
