#!/bin/bash
# Startup script of the night box (Debian 12). Runs at every start; safe to repeat.
set -uo pipefail
REF=$(curl -fsS -H 'Metadata-Flavor: Google' http://169.254.169.254/computeMetadata/v1/instance/attributes/nightbox-ref || echo main)
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q ca-certificates curl git ripgrep bubblewrap python3 python3-bs4 python3-lxml unzip zip iptables unattended-upgrades cron nodejs npm
id runner >/dev/null 2>&1 || useradd -m -s /bin/bash runner
chmod 700 /home/runner
# The agents may use the internet but not this machine's Google identity (the metadata server; port 53 is name lookup).
iptables -C OUTPUT -d 169.254.169.254 -m owner --uid-owner runner -p tcp ! --dport 53 -j REJECT 2>/dev/null ||
  iptables -A OUTPUT -d 169.254.169.254 -m owner --uid-owner runner -p tcp ! --dport 53 -j REJECT
npm install -g --no-fund --no-audit @openai/codex
if [ ! -x /home/runner/.local/bin/agy ]; then
  runuser -u runner -- env HOME=/home/runner bash -c 'curl -fsSL https://antigravity.google/cli/install.sh -o ~/agy_install.sh && bash ~/agy_install.sh'
fi
install -d -m 700 /var/lib/nightbox
# The exact commit is looked up first, because GitHub's plain address can be five minutes old.
cat > /opt/refresh.sh <<R
#!/bin/bash
[ -e /run/nightbox-busy ] && exit 0
C=\$(git ls-remote https://github.com/mayank201181/Claudemacrotrades "refs/heads/$REF" | cut -c1-40)
[ -n "\$C" ] || exit 0
curl -fsSL "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/\$C/scripts/night_box/box.py" -o /opt/box.py.new &&
  python3 -m py_compile /opt/box.py.new && ! cmp -s /opt/box.py.new /opt/box.py &&
  mv /opt/box.py.new /opt/box.py && systemctl restart nightbox
R
rm -f /run/nightbox-busy
bash /opt/refresh.sh
cat > /etc/systemd/system/nightbox.service <<'U'
[Unit]
Description=Night box
After=network-online.target
[Service]
ExecStart=/usr/bin/python3 -u /opt/box.py
Restart=always
RestartSec=20
[Install]
WantedBy=multi-user.target
U
systemctl daemon-reload
systemctl enable nightbox
systemctl restart nightbox
# Picks up a newer runner from the repo within ten minutes, only while no job runs.
echo "*/10 * * * * root bash /opt/refresh.sh >/dev/null 2>&1" > /etc/cron.d/nightbox
echo "night box setup finished"
