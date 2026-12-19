#!/bin/bash
# Run on a lab web node with Session Manager. Only remove this run's temporary file.
set -eu
mountpoint -q /srv/efs
hostname
date -u
findmnt -T /srv/efs
grep -F ' /srv/efs ' /etc/fstab
systemctl is-active efsweb
file=$(mktemp /srv/efs/images/.bench-XXXXXXXX)
trap 'rm -f -- "$file"' EXIT
dd if=/dev/zero of="$file" bs=1M count=64 conv=fdatasync
dd if="$file" of=/dev/null bs=1M iflag=direct
