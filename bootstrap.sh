#!/bin/bash
set -euo pipefail
dnf install -y amazon-efs-utils
mkdir -p /srv/efs
fs_id='${Shared}'
efs_dns="$fs_id.efs.${AWS::Region}.${AWS::URLSuffix}"
echo "$fs_id:/ /srv/efs efs _netdev,tls,noresvport 0 0" >> /etc/fstab
systemctl daemon-reload

# A new mount target can be available before its DNS record resolves.
dns_limit=30
for ((attempt=1; attempt<=dns_limit; attempt++)); do
    if timeout 5s getent ahostsv4 "$efs_dns" >/dev/null; then
        echo "EFS DNS ready: $efs_dns (attempt $attempt)"
        break
    fi
    if (( attempt == dns_limit )); then
        echo "EFS DNS timeout: $efs_dns after $attempt lookups" >&2
        exit 1
    fi
    echo "Waiting for EFS DNS: $efs_dns (attempt $attempt)"
    sleep 10
done

mount_limit=18
for ((attempt=1; attempt<=mount_limit; attempt++)); do
    if mount /srv/efs; then
        if ! mountpoint -q /srv/efs; then
            echo "EFS mount not verified: $fs_id at /srv/efs" >&2
            exit 1
        fi
        echo "EFS mounted: $fs_id at /srv/efs (attempt $attempt)"
        break
    fi
    if (( attempt == mount_limit )); then
        echo "EFS mount failed: $fs_id at /srv/efs after $attempt attempts" >&2
        exit 1
    fi
    sleep 10
done

useradd --system --uid 3106 --no-create-home --shell /sbin/nologin efsweb
mkdir -p /srv/efs/images
chown 3106 /srv/efs/images
chmod 750 /srv/efs/images
# Both initializers publish the same immutable version by atomic rename.
tmp=$(mktemp /srv/efs/.web-XXXXXX)
echo '@@APP@@' | base64 -d | gzip -d > "$tmp"
chmod 644 "$tmp"
mv -f "$tmp" /srv/efs/web-@@VERSION@@.py
cat > /etc/systemd/system/efsweb.service <<'UNIT'
[Unit]
After=network-online.target
Wants=network-online.target
RequiresMountsFor=/srv/efs
[Service]
User=efsweb
ExecStart=/usr/bin/python3 -B /srv/efs/web-@@VERSION@@.py
Restart=on-failure
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/srv/efs/images
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now efsweb
