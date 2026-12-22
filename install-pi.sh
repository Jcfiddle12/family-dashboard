#!/usr/bin/env bash
# Family Dashboard installer for Raspberry Pi OS (with desktop).
# Run from inside the dashboard folder:   bash install-pi.sh
# Safe to run again later to update: your config.json and Family calendar are kept.
set -e

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/family-dashboard"
ME="$(id -un)"

echo "Installing Family Dashboard to $DEST"
mkdir -p "$DEST"
if [ "$SRC" != "$DEST" ]; then
  cp "$SRC/index.html" "$SRC/server.py" "$SRC/setup.html" "$DEST/"
  mkdir -p "$DEST/js" "$DEST/css"
  cp "$SRC"/js/*.js "$DEST/js/"
  cp "$SRC"/css/*.css "$DEST/css/"
  [ -f "$SRC/README.txt" ] && cp "$SRC/README.txt" "$DEST/"
  # Everything on the build's own list, for files in folders not named above
  python3 - "$SRC" "$DEST" <<'PY'
import json, os, shutil, sys
src, dest = sys.argv[1:]
listed = os.path.join(src, "files.json")
for f in json.load(open(listed)) if os.path.exists(listed) else []:
    os.makedirs(os.path.dirname(os.path.join(dest, f)), exist_ok=True)
    shutil.copyfile(os.path.join(src, f), os.path.join(dest, f))
PY
  if [ -f "$DEST/config.json" ]; then
    echo "Keeping your existing config.json"
  else
    cp "$SRC/config.json" "$DEST/"
  fi
  if [ -f "$SRC/family_calendar.json" ] && [ ! -f "$DEST/family_calendar.json" ]; then
    cp "$SRC/family_calendar.json" "$DEST/"
  fi
fi

# The Pi opens the browser itself, so the server shouldn't try to.
python3 - "$DEST/config.json" <<'PY'
import json, os, sys
p = sys.argv[1]
c = json.load(open(p))
c["open_browser"] = False
with open(p + ".tmp", "w") as f:
    json.dump(c, f, indent=2)
os.replace(p + ".tmp", p)
PY
PORT="$(python3 -c "import json;print(json.load(open('$DEST/config.json')).get('port',8765))")"

# Browser
BROWSER="$(command -v chromium || command -v chromium-browser || true)"
if [ -z "$BROWSER" ]; then
  echo "Installing Chromium..."
  sudo apt-get update
  sudo apt-get install -y chromium || sudo apt-get install -y chromium-browser
  BROWSER="$(command -v chromium || command -v chromium-browser)"
fi

# Server: runs in the background, starts at boot, restarts if it ever stops
echo "Setting up the dashboard service..."
sudo tee /etc/systemd/system/family-dashboard.service >/dev/null <<EOF
[Unit]
Description=Family Dashboard
After=network-online.target
Wants=network-online.target

[Service]
User=$ME
WorkingDirectory=$DEST
ExecStart=/usr/bin/python3 $DEST/server.py --no-browser
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now family-dashboard

# Kiosk: opens the dashboard full screen when the desktop starts
cat > "$DEST/kiosk.sh" <<EOF
#!/bin/sh
# Wait up to 60 seconds for the dashboard server to answer
i=0
while [ \$i -lt 60 ]; do
  python3 -c "import urllib.request;urllib.request.urlopen('http://localhost:$PORT/',timeout=2)" 2>/dev/null && break
  i=\$((i+1)); sleep 1
done
exec "$BROWSER" --kiosk --noerrdialogs --disable-infobars --no-first-run \\
  --password-store=basic --disable-session-crashed-bubble --disable-features=Translate \\
  --check-for-update-interval=31536000 "http://localhost:$PORT"
EOF
chmod +x "$DEST/kiosk.sh"

mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/family-dashboard.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Family Dashboard
Exec=$DEST/kiosk.sh
X-GNOME-Autostart-enabled=true
EOF

echo
echo "Done. The dashboard is running at http://localhost:$PORT"
echo "Next:"
echo "  1. Raspberry Pi menu > Preferences > Raspberry Pi Configuration:"
echo "     - System: turn on auto login"
echo "     - Display: turn off Screen Blanking (the dashboard dims itself at night)"
echo "     - Display: turn on the on-screen keyboard if your version has it"
echo "  2. Reboot:  sudo reboot"
echo
echo "Change settings:  nano $DEST/config.json   then   sudo systemctl restart family-dashboard"
echo "See what it's doing:  journalctl -u family-dashboard -f"
