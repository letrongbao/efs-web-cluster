"""Collect a dated AWS snapshot of the EFS demo from the lab's CloudShell."""
import base64
import datetime
import time
import urllib.request
from pathlib import Path

import boto3
from verify import verify


def check():
    session = boto3.Session(region_name='us-east-1')
    account = session.client('sts').get_caller_identity()['Account']
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    stack = session.client('cloudformation').describe_stacks(StackName='efs-web-cluster')['Stacks'][0]
    tags = {t['Key']: t['Value'] for t in stack['Tags']}
    if tags.get('Owner') != 'letrongbao' or tags.get('Project') != 'efs-web-cluster':
        raise RuntimeError('Unexpected stack tags')
    print('22110106 |', account, session.region_name, now.isoformat(timespec='seconds'), stack['StackStatus'])
    out = {o['OutputKey']: o['OutputValue'] for o in stack['Outputs']}
    ids = [out['NodeA'], out['NodeB']]
    fs = out['FileSystem']
    efs = session.client('efs')
    print(fs, 'mount targets')
    mounts = efs.describe_mount_targets(FileSystemId=fs)['MountTargets']
    for m in mounts:
        print(m['AvailabilityZoneName'], m['SubnetId'], m['MountTargetId'], m['LifeCycleState'])
    elb = session.client('elbv2')
    hosts = elb.describe_target_health(TargetGroupArn=out['Targets'])['TargetHealthDescriptions']
    healthy = set()
    for row in hosts:
        host = row['Target']['Id']
        status = row['TargetHealth']
        print(host, row['Target']['Port'], status['State'], status.get('Reason', ''))
        if status['State'] == 'healthy':
            healthy.add(host)
    ssm = session.client('ssm')
    command = """set -eu
hostname
cloud-init status || true
rpm -q amazon-efs-utils
grep -F ' /srv/efs ' /etc/fstab
findmnt -no TARGET,SOURCE,FSTYPE /srv/efs
mountpoint -q /srv/efs
systemctl is-active efsweb
sha256sum /srv/efs/web-*.py
curl -fsS http://localhost:8080/health
echo
"""
    measure = (Path(__file__).parent / 'measure.sh').read_text()
    # Only the temporary benchmark file is removed by this script.
    command += measure[measure.index('file=$(mktemp'):]
    command_id = ssm.send_command(InstanceIds=ids, DocumentName='AWS-RunShellScript',
                                  Parameters={'commands': [command]}, TimeoutSeconds=120)['Command']['CommandId']
    verified = True
    for node in ids:
        for _ in range(40):
            try:
                run = ssm.get_command_invocation(CommandId=command_id, InstanceId=node)
                if run['Status'] not in ('Pending', 'InProgress', 'Delayed'):
                    break
            except ssm.exceptions.InvocationDoesNotExist:
                pass
            time.sleep(2)
        else:
            raise RuntimeError('SSM timeout on ' + node)
        print(node, run['Status'], run['StandardOutputContent'].strip())
        print(run['StandardErrorContent'].strip())
        verified &= run['Status'] == 'Success'
    if healthy != set(ids) or len(healthy) != 2:
        raise RuntimeError('Need two healthy targets')
    if len({m['AvailabilityZoneName'] for m in mounts if m['LifeCycleState']=='available'}) != 2:
        raise RuntimeError('Need two available mount targets')
    url = out['WebURL']
    print('ALB', url)
    with urllib.request.urlopen(url, timeout=12) as response:
        if b'/images/' not in response.read():
            raise RuntimeError('Unexpected landing page')
    png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
    verify(url, url, png)
    if not verified:
        raise RuntimeError('Review SSM output above')
    print('PASS | two AZs, two healthy targets, shared image read on a different host')


if __name__ == '__main__':
    check()
