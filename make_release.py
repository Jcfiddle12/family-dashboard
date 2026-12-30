"""Builds Family-Dashboard-<version>.zip and manifest.json from a repo checkout.
usage: python3 make_release.py <repo dir> <branch> [notes]
The zip goes in <repo>/builds; manifest.json points at it on that branch."""
import fnmatch
import glob
import hashlib
import json
import os
import re
import sys
import zipfile


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


repo, branch = sys.argv[1], sys.argv[2]
out = os.path.join(repo, 'builds')
ver = re.search(r'APP_VERSION = "([^"]+)"', read(os.path.join(repo, 'server.py'))).group(1)
# Exactly what goes in the zip, besides the list of files made here. A new folder only has to be added to this list:
# updates (from 1.4.2 on) and the installers copy whatever is listed. Anything else in the folder, like someone's own data files, stays out.
FILES = ['server.py', 'index.html', 'setup.html', 'config.json', 'README.txt', 'install-android.sh', 'install-pi.sh',
         'Start Dashboard.bat', 'js/*.js', 'css/*.css']
NOT_IN_ZIP = ['.*', 'manifest.json', 'README.md', 'CHANGELOG.md', 'ROADMAP.md', 'make_release.py', 'builds', 'tests']
# patch notes come from this version's section of CHANGELOG.md
notes = ''
cl = os.path.join(repo, 'CHANGELOG.md')
if os.path.exists(cl):
    m = re.search(r'^## ' + re.escape(ver) + r'\b[^\n]*\n(.*?)(?=^## |\Z)', read(cl), re.S | re.M)
    notes = m.group(1).strip() if m else ''
if not notes:
    sys.exit('Add a "## %s" section to CHANGELOG.md first.' % ver)
if branch not in ('dev', 'live'):
    sys.exit('The branch must be dev or live.')
if json.loads(read(os.path.join(repo, 'config.json'))).get('setup_complete'):
    sys.exit("config.json is a family's own settings, not the blank one. Nothing was built.")
# the notes ride along in js/notes.js: every updater copies js files, so the popup works however it was installed
write(os.path.join(repo, 'js', 'notes.js'), '"use strict";\n/* Made by make_release.py: this build\'s patch notes, for the What\'s new popup. */\nvar BUILD_NOTES=' + json.dumps({"version": ver, "notes": notes}) + ';\n')
# the build knows which channel it was made for (the bug button only shows on Dev builds)
srv = os.path.join(repo, 'server.py')
code = read(srv)
code, n = re.subn(r'(?m)^BUILD_CHANNEL = "\w+"', 'BUILD_CHANNEL = "%s"' % branch, code)
if n != 1:
    sys.exit('server.py has no BUILD_CHANNEL line.')
write(srv, code)
files = ['files.json']
for pattern in FILES:
    found = sorted(glob.glob(os.path.join(glob.escape(repo), pattern)))
    if not found:
        sys.exit('Missing from the repo: ' + pattern)
    files += [os.path.relpath(p, repo).replace(os.sep, '/') for p in found]
# what an update copies: all of it, except the blank settings, which never replace a family's own
listed = [f for f in files if f != 'config.json']
tops = {f.split('/')[0] for f in files}
for f in sorted(os.listdir(repo)):
    if f not in tops and not any(fnmatch.fnmatch(f, p) for p in NOT_IN_ZIP):
        print('Not in the zip (add it to FILES in make_release.py if it belongs there): ' + f)
name = 'Family-Dashboard-%s.zip' % ver
os.makedirs(out, exist_ok=True)
zp = os.path.join(out, name)
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('Family Dashboard/files.json', json.dumps(listed, indent=1))
    for rel in files[1:]:
        z.write(os.path.join(repo, rel), 'Family Dashboard/' + rel)
with open(zp, 'rb') as f:
    sha = hashlib.sha256(f.read()).hexdigest()
man = {"version": ver,
       "url": "https://raw.githubusercontent.com/Jcfiddle12/family-dashboard/%s/builds/%s" % (branch, name),
       "sha256": sha, "files": listed, "notes": notes}
write(os.path.join(repo, 'manifest.json'), json.dumps(man, indent=2))
print(name, sha)
