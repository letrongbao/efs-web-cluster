"""Read the original 22 December reboot window, even after EC2 shutdown."""
import datetime as dt
import json
from pathlib import Path
import boto3

zone = dt.timezone(dt.timedelta(hours=7))
start = dt.datetime(2026, 12, 22, 16, 12, tzinfo=zone)
end = start + dt.timedelta(minutes=9)
session = boto3.Session(region_name="us-east-1")
account = session.client("sts").get_caller_identity()["Account"]
if account != "944179670779":
    raise SystemExit("Wrong Learner Lab")
cw = session.client("cloudwatch")
tg = "targetgroup/efs-we-WebTa-1NVOS3KHMP2K/02e8b2338477a111"
fs = "fs-0b01a92f0b88afc04"
found = set()
for page in cw.get_paginator("list_metrics").paginate(
        Namespace="AWS/ApplicationELB", MetricName="HealthyHostCount",
        Dimensions=[dict(Name="TargetGroup", Value=tg)]):
    for metric in page["Metrics"]:
        dims = {d["Name"]: d["Value"] for d in metric["Dimensions"]}
        if set(dims) == {"LoadBalancer", "TargetGroup"} and dims["TargetGroup"] == tg:
            found.add(dims["LoadBalancer"])
if len(found) != 1:
    raise SystemExit(f"Expected one matching ALB, got {found}")
lb = found.pop()
now = dt.datetime.now(zone).isoformat(timespec="seconds")
print("22110106 | AWS CloudWatch |", account, session.region_name, now)
print(lb, tg, fs, sep="\n")
result = dict(account=account, region=session.region_name, collected=now,
              start=start.isoformat(), end_exclusive=end.isoformat(), period=60)
for ns, name, dims in [
        ("AWS/ApplicationELB", "HealthyHostCount", dict(LoadBalancer=lb, TargetGroup=tg)),
        ("AWS/EFS", "ClientConnections", dict(FileSystemId=fs))]:
    points = cw.get_metric_statistics(
        Namespace=ns, MetricName=name, StartTime=start, EndTime=end, Period=60,
        Statistics=["Minimum", "Average", "Maximum"],
        Dimensions=[dict(Name=k, Value=v) for k, v in dims.items()])["Datapoints"]
    rows = {p["Timestamp"].astimezone(zone).isoformat():
            [p[k] for k in ("Minimum", "Average", "Maximum")] for p in points}
    result[name] = dict(namespace=ns, dimensions=dims, min_avg_max=rows)
    print(ns, name, "22/12/2026 UTC+7 | min avg max")
    for minute in range(9):
        stamp = start + dt.timedelta(minutes=minute)
        values = rows.get(stamp.isoformat())
        print(stamp.strftime("%H:%M"), *(values or ["no sample"]))
path = Path("cloudwatch-" + now[:19].replace(":", "") + ".json")
with path.open("x") as f:
    json.dump(result, f, indent=2, sort_keys=True)
print(path)
