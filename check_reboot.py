"""Collect before/after evidence. This script never reboots or mounts a host."""
import argparse
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.request
from uuid import UUID

from verify import verify

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
DIGEST = hashlib.sha256(PNG).hexdigest()
PHASES = ('before', 'after-a', 'after-b')
REGION = 'us-east-1'
STACK = 'efs-web-cluster'


def read_both(url, hosts, attempts=20):
    if len(hosts) != 2:
        raise ValueError('Expected two distinct hostnames')
    seen = set()
    for _ in range(attempts):
        with urllib.request.urlopen(url.rstrip('/') + '/images/' + DIGEST + '.png', timeout=12) as r:
            node = r.headers.get('X-Node')
            if r.status != 200 or node not in hosts:
                raise ValueError('Unexpected ALB response or node')
            actual = hashlib.sha256(r.read(len(PNG) + 1)).hexdigest()
            if actual != DIGEST or r.headers.get('X-SHA256') != actual:
                raise ValueError('Image mismatch on ' + node)
        if node not in seen:
            print('GET', node, actual, 'MATCH')
        seen.add(node)
        if seen == hosts:
            return
        time.sleep(0.2)
    raise RuntimeError('Missing ALB response from ' + str(hosts - seen))


def probe(ssm, ids, fs):
    from botocore.exceptions import WaiterError

    if not re.fullmatch('fs-[0-9a-f]+', fs):
        raise ValueError('Invalid EFS ID')
    script = f"""set -eu
hostname
cat /proc/sys/kernel/random/boot_id
grep -Fx '{fs}:/ /srv/efs efs _netdev,tls,noresvport 0 0' /etc/fstab
findmnt -rn -M /srv/efs -t nfs4 -o TARGET,SOURCE,FSTYPE
systemctl is-active efsweb
curl --max-time 5 -fsS http://localhost:8080/health
echo
"""
    command = ssm.send_command(InstanceIds=list(ids.values()), DocumentName='AWS-RunShellScript',
                               Parameters={'commands': [script], 'executionTimeout': ['30']},
                               TimeoutSeconds=60)['Command']['CommandId']
    nodes = {}
    for key, instance in ids.items():
        args = dict(CommandId=command, InstanceId=instance)
        try:
            ssm.get_waiter('command_executed').wait(**args, WaiterConfig={'Delay': 2, 'MaxAttempts': 35})
        except WaiterError as exc:
            last = exc.last_response or {}
            print(instance, last.get('Status'), last.get('StandardOutputContent', ''),
                  last.get('StandardErrorContent', ''))
            raise
        response = ssm.get_command_invocation(**args)
        lines = response['StandardOutputContent'].strip().splitlines()
        if response['Status'] != 'Success' or len(lines) != 6 or lines[-2:] != ['active', 'ok']:
            raise RuntimeError(f'{instance}: unexpected probe output {lines}')
        host, boot, fstab, mount, service, health = lines
        nodes[key] = dict(host=host, boot=str(UUID(boot)), fstab=fstab, mount=mount,
                          service=service, health=health)
        print(key, instance, host, 'boot_id', boot)
        print(fstab, '|', mount, '|', service, health)
    return nodes


def compare(previous, current):
    for field in ('account', 'region', 'stack_id', 'instances', 'efs', 'sha256'):
        if previous[field] != current[field]:
            raise ValueError('Different run: ' + field)
    expected = {'after-a': 'A', 'after-b': 'B'}[current['phase']]
    if previous['phase'] != PHASES[PHASES.index(current['phase']) - 1]:
        raise ValueError('Wrong previous phase')
    changed = {key for key in 'AB' if previous['nodes'][key]['boot'] != current['nodes'][key]['boot']}
    if changed != {expected}:
        raise ValueError(f'Expected reboot of {expected} only, observed {sorted(changed)}')


def main():
    import boto3
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=PHASES)
    parser.add_argument('--account', required=True, help='Expected Learner Lab account ID')
    parser.add_argument('--run', required=True, type=Path, help='Separate directory for each trial')
    args = parser.parse_args()
    args.run.mkdir(parents=True, exist_ok=True)
    target = args.run / (args.phase + '.json')
    if target.exists():
        raise FileExistsError(f'Preserving {target}. Use a new directory for a new trial.')
    previous = None
    if args.phase != 'before':
        prior = PHASES[PHASES.index(args.phase) - 1]
        previous = json.loads((args.run / (prior + '.json')).read_text(encoding='utf-8'))

    session = boto3.Session(region_name=REGION)
    account = session.client('sts').get_caller_identity()['Account']
    if account != args.account:
        raise ValueError('Check Learner Lab account')
    stack = session.client('cloudformation').describe_stacks(StackName=STACK)['Stacks'][0]
    tags = {t['Key']: t['Value'] for t in stack['Tags']}
    if tags.get('Project') != STACK or tags.get('Owner') != 'letrongbao':
        raise ValueError('Unexpected stack tags')
    out = {o['OutputKey']: o['OutputValue'] for o in stack['Outputs']}
    ids = {k: out['Node' + k] for k in 'AB'}
    rows = session.client('elbv2').describe_target_health(TargetGroupArn=out['Targets'])
    targets = rows['TargetHealthDescriptions']
    ready = {r['Target']['Id'] for r in targets if r['TargetHealth']['State'] == 'healthy'}
    if len(targets) != 2 or len(ready) != 2 or ready != set(ids.values()):
        raise RuntimeError('Wait for both stack nodes to become healthy')
    stamp = datetime.now(timezone(timedelta(hours=7))).isoformat(timespec='seconds')
    print('22110106 |', account, REGION, stamp, args.phase, '| ALB Healthy 2/2')
    nodes = probe(session.client('ssm'), ids, out['FileSystem'])
    record = dict(phase=args.phase, time=stamp, account=account, region=REGION,
                  stack_id=stack['StackId'], instances=ids, efs=out['FileSystem'],
                  nodes=nodes, sha256=DIGEST, healthy=sorted(ready))
    if previous is None:
        verify(out['WebURL'], out['WebURL'], PNG)
    else:
        compare(previous, record)
    read_both(out['WebURL'], {node['host'] for node in nodes.values()})
    with target.open('x', encoding='utf-8') as f:
        json.dump(record, f, indent=2)
    print('PASS', args.phase, target)


if __name__ == '__main__':
    main()
