"""Offline checks for reboot evidence. No AWS account required."""
import io
import unittest
from unittest.mock import patch

from check_reboot import DIGEST, PNG, compare, read_both


def snapshot(phase, a, b):
    return dict(account='lab', region='us-east-1', stack_id='stack-1',
                instances={'A': 'i-a', 'B': 'i-b'}, efs='fs-1', sha256=DIGEST,
                phase=phase, nodes={'A': {'boot': a}, 'B': {'boot': b}})


def response(host, data=PNG):
    r = io.BytesIO(data)
    r.status = 200
    r.headers = {'X-Node': host, 'X-SHA256': DIGEST}
    return r


class TestReboot(unittest.TestCase):
    def test_rolling_reboot(self):
        first = snapshot('before', 'a0', 'b0')
        second = snapshot('after-a', 'a1', 'b0')
        compare(first, second)
        compare(second, snapshot('after-b', 'a1', 'b1'))

    def test_requires_only_expected_boot_to_change(self):
        first = snapshot('before', 'a0', 'b0')
        for a, b in [('a0', 'b0'), ('a0', 'b1'), ('a1', 'b1')]:
            with self.subTest(a=a, b=b), self.assertRaisesRegex(ValueError, 'Expected reboot'):
                compare(first, snapshot('after-a', a, b))

    def test_cannot_skip_a_or_replace_storage(self):
        first = snapshot('before', 'a0', 'b0')
        with self.assertRaisesRegex(ValueError, 'phase'):
            compare(first, snapshot('after-b', 'a0', 'b1'))
        second = snapshot('after-a', 'a1', 'b0')
        second['efs'] = 'fs-2'
        with self.assertRaisesRegex(ValueError, 'efs'):
            compare(first, second)

    @patch('check_reboot.time.sleep')
    @patch('check_reboot.urllib.request.urlopen')
    def test_reads_original_from_both_without_upload(self, request, sleep):
        request.side_effect = [response('A'), response('A'), response('B')]
        read_both('http://lab/', {'A', 'B'})
        self.assertEqual(request.call_count, 3)
        for call in request.call_args_list:
            self.assertEqual(call.args, ('http://lab/images/' + DIGEST + '.png',))
            self.assertNotIn('data', call.kwargs)

    @patch('check_reboot.urllib.request.urlopen')
    def test_corrupt_bytes_fail_even_with_correct_header(self, request):
        request.return_value = response('A', b'changed')
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            read_both('http://lab', {'A', 'B'})

    @patch('check_reboot.time.sleep')
    @patch('check_reboot.urllib.request.urlopen')
    def test_same_node_cannot_pass(self, request, sleep):
        request.side_effect = [response('A'), response('A')]
        with self.assertRaisesRegex(RuntimeError, 'Missing ALB'):
            read_both('http://lab', {'A', 'B'}, attempts=2)
