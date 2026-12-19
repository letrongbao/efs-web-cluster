"""Check that different web nodes can return the same bytes. No AWS credentials."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import urllib.request
import urllib.error


def verify(writer, reader, data, attempts=20):
    digest = hashlib.sha256(data).hexdigest()
    request = urllib.request.Request(writer.rstrip('/') + '/images', data=data,
                                     headers={'Content-Type': 'application/octet-stream'})
    with urllib.request.urlopen(request, timeout=15) as response:
        info = json.load(response)
        if response.status != 201 or info['host'] != response.headers['X-Node']:
            raise ValueError('Unexpected upload response')
    if info['sha256'] != digest or info['id'] not in (digest+'.png', digest+'.jpg'):
        raise ValueError('Upload digest mismatch')
    print('Write:', info['host'], info['id'])
    for i in range(attempts):
        with urllib.request.urlopen(reader.rstrip('/') + '/images/' + info['id'], timeout=15) as r:
            node = r.headers['X-Node']
            actual = hashlib.sha256(r.read()).hexdigest()
            if actual != digest or r.headers['X-SHA256'] != actual:
                raise ValueError('Read digest mismatch')
            if node and node != info['host']:
                print('Read:', node, actual, 'MATCH')
                return
        time.sleep(0.2)
    raise RuntimeError('Only one node observed. Check target health and retry.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('web_url')
    parser.add_argument('image', type=Path)
    args = parser.parse_args()
    verify(args.web_url, args.web_url, args.image.read_bytes())
