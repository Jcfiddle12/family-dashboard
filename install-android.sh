#!/data/data/com.termux/files/usr/bin/bash
# Family Dashboard installer for an Android tablet, run inside the Termux app.
# Run:   bash install-android.sh
# Safe to run again later to update: your settings and Family calendar are kept.
set -e

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/family-dashboard"

echo
echo "== Family Dashboard: tablet install =="
echo

echo "Installing Python (a minute or two the first time)..."
pkg update -y >/dev/null 2>&1 || true
pkg install -y python >/dev/null
python -m pip install --quiet --disable-pip-version-check tzdata >/dev/null 2>&1 || echo "  (tzdata skipped; time zones will still work)"

echo "Copying the dashboard to $DEST"
mkdir -p "$DEST"
if [ "$SRC" != "$DEST" ]; then
  cp "$SRC/index.html" "$SRC/server.py" "$SRC/setup.html" "$DEST/"
  mkdir -p "$DEST/js" "$DEST/css"
  cp "$SRC"/js/*.js "$DEST/js/"
  cp "$SRC"/css/*.css "$DEST/css/"
  [ -f "$SRC/README.txt" ] && cp "$SRC/README.txt" "$DEST/"
  # Everything on the build's own list, for files in folders not named above
  python - "$SRC" "$DEST" <<'PY'
import json, os, shutil, sys
src, dest = sys.argv[1:]
listed = os.path.join(src, "files.json")
for f in json.load(open(listed)) if os.path.exists(listed) else []:
    os.makedirs(os.path.dirname(os.path.join(dest, f)), exist_ok=True)
    shutil.copyfile(os.path.join(src, f), os.path.join(dest, f))
PY
  if [ -f "$DEST/config.json" ]; then
    echo "  Keeping your existing settings"
  else
    cp "$SRC/config.json" "$DEST/"
  fi
  if [ -f "$SRC/family_calendar.json" ] && [ ! -f "$DEST/family_calendar.json" ]; then
    cp "$SRC/family_calendar.json" "$DEST/"
  fi
fi

# The kiosk browser opens the page, so the server shouldn't try to.
python - "$DEST/config.json" <<'PY'
import json, os, sys
p = sys.argv[1]
c = json.load(open(p))
c["open_browser"] = False
with open(p + ".tmp", "w") as f:
    json.dump(c, f, indent=2)
os.replace(p + ".tmp", p)
PY

# Runner: starts the server and starts it again if it ever stops
cat > "$DEST/runner.sh" <<'RUNNER'
#!/data/data/com.termux/files/usr/bin/sh
cd "$HOME/family-dashboard" || exit 1
echo $$ > runner.pid
while true; do
  python server.py --no-browser &
  echo $! > server.pid
  wait $!
  echo "$(date): dashboard stopped, starting it again in 3 seconds"
  sleep 3
done
RUNNER
chmod +x "$DEST/runner.sh"

# Start script: keeps the tablet from putting the server to sleep, uses the tablet's time zone
cat > "$DEST/start.sh" <<'EOF'
#!/data/data/com.termux/files/usr/bin/sh
termux-wake-lock 2>/dev/null
TZ="$(getprop persist.sys.timezone 2>/dev/null)"
[ -n "$TZ" ] && export TZ
cd "$HOME/family-dashboard" || exit 1
for f in runner.pid server.pid; do
  if [ -f "$f" ] && kill -0 "$(cat $f)" 2>/dev/null; then kill "$(cat $f)" 2>/dev/null; fi
done
sleep 1
nohup sh runner.sh >> server.log 2>&1 &
EOF
chmod +x "$DEST/start.sh"

# Start automatically when the tablet turns on (needs the Termux:Boot app)
mkdir -p "$HOME/.termux/boot"
cp "$DEST/start.sh" "$HOME/.termux/boot/start-family-dashboard"
chmod +x "$HOME/.termux/boot/start-family-dashboard"

echo "Starting the dashboard..."
sh "$DEST/start.sh"
sleep 2
PORT="$(python -c "import json;print(json.load(open('$DEST/config.json')).get('port',8765))")"
if python -c "import urllib.request;urllib.request.urlopen('http://localhost:$PORT/api/config',timeout=5)" 2>/dev/null; then
  echo "  Running at http://localhost:$PORT"
else
  echo "  It didn't answer yet. Check $DEST/server.log, or run:  sh ~/family-dashboard/start.sh"
fi

cat <<EOF

== Almost done. On the tablet: ==

1. Open the Termux:Boot app once, so the dashboard starts when the tablet turns on.
2. Settings > Apps > Termux > Battery > Unrestricted.
   Do the same for Termux:Boot. This stops Android from closing the dashboard.
3. Open Fully Kiosk Browser and set:
     Start URL:  http://localhost:$PORT
   Then open it. The setup wizard walks you through the rest.

Restart the dashboard any time:   sh ~/family-dashboard/start.sh
See what it's doing:              tail -f ~/family-dashboard/server.log
EOF
