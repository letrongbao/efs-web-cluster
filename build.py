"""Generate a standalone CloudFormation template from the reviewed source files."""
import base64
import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
resources = {}
params = {}


def ref(key):
    return {'Ref': key}


def add(name, kind, **props):
    resources[name] = {'Type': 'AWS::' + kind, 'Properties': props}
    return ref(name)


def tags(name):
    return [{'Key': k, 'Value': v} for k, v in
            [('Project', 'efs-web-cluster'), ('Owner', ref('Owner')), ('Name', name)]]


for key, kind in [('VpcId', 'VPC'), ('SubnetAId', 'Subnet'), ('SubnetBId', 'Subnet'),
                  ('AlbId', 'SecurityGroup'), ('EfsId', 'SecurityGroup'), ('WebId', 'SecurityGroup')]:
    params[key] = {'Type': 'AWS::EC2::' + kind + '::Id'}
params['Owner'] = {'Type': 'String', 'Default': 'letrongbao', 'MinLength': 1}
params['Client'] = {'Type': 'String', 'Description': 'Demo computer public IPv4 with /32 suffix',
                    'AllowedPattern': r'(?:[0-9]{1,3}\.){3}[0-9]{1,3}/32'}
params['Ami'] = {'Type': 'AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>',
                 'Default': '/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64'}

fs = add('Shared', 'EFS::FileSystem', Encrypted=True, PerformanceMode='generalPurpose',
         ThroughputMode='bursting', FileSystemTags=tags('efs-shared'))
app = (HERE / 'app.py').read_text(encoding='utf-8').encode()
init = (HERE / 'bootstrap.sh').read_text(encoding='utf-8')
init = init.replace('@@APP@@', base64.b64encode(gzip.compress(app, mtime=0)).decode())
init = init.replace('@@VERSION@@', hashlib.sha256(app).hexdigest()[:12])
assert len(init.encode()) < 16384
parts = init.split('@@FS@@')
assert len(parts) == 2
nodes = []
subnets = []
for az in 'AB':
    subnet = ref('Subnet' + az + 'Id')
    subnets.append(subnet)
    add('Mount' + az, 'EFS::MountTarget', FileSystemId=fs, SubnetId=subnet,
        SecurityGroups=[ref('EfsId')])
    name = 'Web' + az
    nodes.append({'Id': add(name, 'EC2::Instance', ImageId=ref('Ami'), InstanceType='t3.micro',
                  IamInstanceProfile='LabInstanceProfile', Tags=tags('efs-' + name),
                  MetadataOptions={'HttpTokens': 'required'},
                  NetworkInterfaces=[dict(DeviceIndex='0', AssociatePublicIpAddress=True,
                                          GroupSet=[ref('WebId')], SubnetId=subnet)],
                  UserData={'Fn::Base64': {'Fn::Join': ['', [parts[0], fs, parts[1]]]}})})
    resources[name]['DependsOn'] = ['MountA', 'MountB']

elb = 'ElasticLoadBalancingV2::'
lb = add('Balancer', elb + 'LoadBalancer', Scheme='internet-facing', Type='application',
         SecurityGroups=[ref('AlbId')], Subnets=subnets, Tags=tags('efs-alb'))
tg = add('WebTargets', elb + 'TargetGroup', VpcId=ref('VpcId'), Port=8080, Protocol='HTTP',
         TargetType='instance', Targets=nodes, HealthCheckPath='/health',
         HealthyThresholdCount=2, HealthCheckIntervalSeconds=15, Tags=tags('efs-targets'))
listener = add('Http', elb + 'Listener', LoadBalancerArn=lb, Protocol='HTTP', Port=80,
               DefaultActions=[dict(Type='fixed-response', FixedResponseConfig={'StatusCode': '403'})])
add('AllowDemo', elb + 'ListenerRule', ListenerArn=listener, Priority=1,
    Conditions=[dict(Field='source-ip', SourceIpConfig={'Values': [ref('Client')]})],
    Actions=[dict(Type='forward', TargetGroupArn=tg)])
outputs = {'WebURL': {'Value': {'Fn::Sub': 'http://$' + '{Balancer.DNSName}/'}},
           'FileSystem': {'Value': fs}, 'Targets': {'Value': tg},
           'NodeA': {'Value': ref('WebA')}, 'NodeB': {'Value': ref('WebB')}}
template = dict(AWSTemplateFormatVersion='2010-09-09', Parameters=params,
                Resources=resources, Outputs=outputs)
if __name__ == '__main__':
    print(json.dumps(template, indent=2))
