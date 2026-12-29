"""Check image availability via ALB. Does not stop or start instances."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import time
import urllib.request
import zlib

from check_reboot import PNG, REGION, STACK, probe

PHASES = ('before', 'a-stopped', 'restored')


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def sample(stack_id, label):
    # Use a distinct valid PNG for each deployment and phase.
    chunk = b'tEXtComment\x00' + (stack_id.split('/')[-1] + '-' + label).encode('ascii')
    return (PNG[:-12] + struct.pack('>I', len(chunk) - 4) + chunk
            + struct.pack('>I', zlib.crc32(chunk)) + PNG[-12:])


def request(url, data, hosts, upload=False):
    digest = hashlib.sha256(data).hexdigest()
    name = digest + '.png'
    req = urllib.request.Request(url.rstrip('/') + '/images' + ('' if upload else '/' + name),
                                 data=data if upload else None,
                                 headers={'Content-Type': 'application/octet-stream'})
    with urllib.request.urlopen(req, timeout=12) as response:
        node = response.headers.get('X-Node')
        if node not in hosts or response.geturl() != req.full_url:
            raise ValueError('Unexpected node or redirect')
        if upload:
            info = json.load(response)
            if response.status != 201 or (info['id'], info['host'], info['sha256']) != (name, node, digest):
                raise ValueError('Upload mismatch')
        else:
            actual = hashlib.sha256(response.read(len(data) + 1)).hexdigest()
            if response.status != 200 or actual != digest or response.headers.get('X-SHA256') != actual:
                raise ValueError('Read mismatch')
        print(stamp(), req.get_method(), response.status, node, digest, 'MATCH', flush=True)
        return node


def read_all(url, data, hosts, attempts=20):
    seen = set()
    for _ in range(attempts):
        seen.add(request(url, data, hosts))
        if seen == hosts:
            return
        time.sleep(0.2)
    raise RuntimeError(f'Missing hosts: {hosts - seen}')


def check_state(ids, states, targets, stopped):
    if len(set(ids.values())) != 2 or set(states) != set(ids.values()) or set(targets) != set(states):
        raise ValueError('Unexpected node set')
    for key, instance in ids.items():
        if key == 'A' and stopped:
            if states[instance] != 'stopped' or targets[instance] not in ('unused', 'unhealthy'):
                raise ValueError('Wait for A to stop and leave rotation')
        elif (states[instance], targets[instance]) != ('running', 'healthy'):
            raise ValueError(f'Wait for {key} to be running and healthy')


def main():
    import boto3
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=PHASES)
    parser.add_argument('--stack-id', required=True)
    parser.add_argument('--run', required=True, type=Path)
    args = parser.parse_args()
    args.run.mkdir(parents=True, exist_ok=True)
    phase = args.phase
    file = args.run / (phase + '.json')
    if file.exists():
        raise FileExistsError(file)
    s = boto3.Session(region_name=REGION)
    account = s.client('sts').get_caller_identity()['Account']
    prefix = f'arn:aws:cloudformation:{REGION}:{account}:stack/{STACK}/'
    if not args.stack_id.startswith(prefix):
        raise ValueError('Check account and stack ARN')
    stack = s.client('cloudformation').describe_stacks(StackName=args.stack_id)['Stacks'][0]
    tags = {t['Key']: t['Value'] for t in stack['Tags']}
    if tags.get('Project') != STACK or tags.get('Owner') != 'letrongbao' or stack['StackStatus'] not in (
            'CREATE_COMPLETE', 'UPDATE_COMPLETE'):
        raise ValueError('Check stack ownership and state')
    out = {o['OutputKey']: o['OutputValue'] for o in stack['Outputs']}
    ids = {k: out['Node' + k] for k in 'AB'}
    identity = dict(stack=stack['StackId'], efs=out['FileSystem'], instances=ids)
    prior = None
    if phase != 'before':
        prev = PHASES[PHASES.index(phase) - 1]
        prior = json.loads((args.run / (prev + '.json')).read_text())
        if prior['identity'] != identity or prior['phase'] != prev:
            raise ValueError('Wrong run or phase')
    stopped = phase == 'a-stopped'
    print(stamp(), account, REGION, phase, stack['StackStatus'], out['FileSystem'])

    def snapshot():
        ec2 = s.client('ec2').describe_instances(InstanceIds=list(ids.values()))
        states = {i['InstanceId']: i['State']['Name'] for r in ec2['Reservations'] for i in r['Instances']}
        rows = s.client('elbv2').describe_target_health(TargetGroupArn=out['Targets'])['TargetHealthDescriptions']
        targets = {r['Target']['Id']: r['TargetHealth']['State'] for r in rows}
        for k, i in ids.items():
            print(stamp(), k, i, 'EC2', states.get(i), 'ALB', targets.get(i))
        if len(rows) != 2:
            raise ValueError('Expected exactly two registered targets')
        check_state(ids, states, targets, stopped)
        return dict(time=stamp(), instances=states, targets=targets)

    start = snapshot()
    active = {'B': ids['B']} if stopped else ids
    nodes = probe(s.client('ssm'), active, out['FileSystem'])
    hosts = {node['host'] for node in nodes.values()}
    if len(hosts) != len(active):
        raise ValueError('Duplicate hostname')
    if prior and prior['nodes']['B']['boot'] != nodes['B']['boot']:
        raise ValueError('B restarted during the test')
    if phase == 'restored':
        before = json.loads((args.run / 'before.json').read_text())
        if before['identity'] != identity or nodes['A']['boot'] == before['nodes']['A']['boot']:
            raise ValueError('Check restored instance A')
    url = out['WebURL']
    old, new = (sample(stack['StackId'], label) for label in ('before', 'a-stopped'))
    if phase == 'before':
        request(url, old, hosts, upload=True)
    read_all(url, old, hosts)
    if stopped:
        request(url, new, hosts, upload=True)
        for _ in range(3):
            read_all(url, new, hosts)
    if phase == 'restored':
        read_all(url, new, hosts)
    record = dict(identity=identity, phase=phase, start=start, nodes=nodes, end=snapshot())
    with file.open('x') as f:
        json.dump(record, f, indent=2)
    print(stamp(), 'PASS', phase)


if __name__ == '__main__':
    main()
