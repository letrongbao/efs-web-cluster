#!/bin/bash
set -euo pipefail
dnf install -y amazon-efs-utils
mkdir -p /srv/efs
echo '@@FS@@:/ /srv/efs efs _netdev,tls,noresvport 0 0' >> /etc/fstab
systemctl daemon-reload
for n in {1..18}; do
    mount /srv/efs && break
    sleep 10
done
mountpoint -q /srv/efs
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
