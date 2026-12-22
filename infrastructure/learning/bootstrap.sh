#!/bin/bash
set -euo pipefail

# Stop the learning server two hours after each boot.
cat > /etc/systemd/system/learning-auto-stop.service <<'EOF'
[Unit]
Description=Stop the temporary learning server

[Service]
Type=oneshot
ExecStart=/usr/sbin/shutdown -h now
EOF

cat > /etc/systemd/system/learning-auto-stop.timer <<'EOF'
[Unit]
Description=Limit the learning server session to two hours

[Timer]
OnBootSec=2h
Unit=learning-auto-stop.service

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now learning-auto-stop.timer

# Install Docker and the agent used by Session Manager.
dnf install -y docker amazon-ssm-agent

# Start both services and enable them after a reboot.
systemctl enable --now docker
systemctl enable --now amazon-ssm-agent

# Prepare a directory for the application.
install -d -m 0750 \
  -o ec2-user \
  -g ec2-user \
  /opt/banking-risk

# Allow ec2-user to run Docker.
usermod -aG docker ec2-user

# Install Docker Compose for the ARM64 server.
install -d -m 0755 /usr/local/lib/docker/cli-plugins

curl --fail --location --retry 3 \
  "https://github.com/docker/compose/releases/download/v5.6.0/docker-compose-linux-aarch64" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose

chmod 0755 /usr/local/lib/docker/cli-plugins/docker-compose

# Confirm installation in the server's startup logs.
docker --version
docker compose version