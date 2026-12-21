"""Builds Family-Dashboard-<version>.zip and manifest.json from a repo checkout.
usage: python3 make_release.py <repo dir> <branch> [notes]
The zip goes in <repo>/builds; manifest.json points at it on that branch."""
import sys, os, re, zipfile, hashlib, json
repo, branch = sys.argv[1], sys.argv[2]
out = os.path.join(repo, 'builds')
ver = re.search(r'APP_VERSION = "([^"]+)"', open(os.path.join(repo, 'server.py')).read()).group(1)
SKIP = {'manifest.json', 'README.md', 'CHANGELOG.md', '.gitignore', 'make_release.py'}
# patch notes come from this version's section of CHANGELOG.md
notes = ''
cl = os.path.join(repo, 'CHANGELOG.md')
if os.path.exists(cl):
    m = re.search(r'^## ' + re.escape(ver) + r'\b[^\n]*\n(.*?)(?=^## |\Z)', open(cl).read(), re.S | re.M)
    notes = m.group(1).strip() if m else ''
if not notes:
    sys.exit('Add a "## %s" section to CHANGELOG.md first.' % ver)
# the notes ride along in js/notes.js: every updater copies js files, so the popup works however it was installed
with open(os.path.join(repo, 'js', 'notes.js'), 'w', encoding='utf-8') as f:
    f.write('"use strict";\n/* Made by make_release.py: this build\'s patch notes, for the What\'s new popup. */\nvar BUILD_NOTES=' + json.dumps({"version": ver, "notes": notes}) + ';\n')
# the build knows which channel it was made for (the bug button only shows on Dev builds)
if branch not in ('dev', 'live'):
    sys.exit('The branch must be dev or live.')
srv = os.path.join(repo, 'server.py')
code = open(srv, encoding='utf-8').read()
code, n = re.subn(r'(?m)^BUILD_CHANNEL = "\w+"', 'BUILD_CHANNEL = "%s"' % branch, code)
if n != 1:
    sys.exit('server.py has no BUILD_CHANNEL line.')
open(srv, 'w', encoding='utf-8').write(code)
name = 'Family-Dashboard-%s.zip' % ver
os.makedirs(out, exist_ok=True)
zp = os.path.join(out, name)
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d not in ('cache', 'backups', '__pycache__', 'builds', 'tests'))
        for f in sorted(files):
            rel = os.path.relpath(os.path.join(root, f), repo).replace(os.sep, '/')
            if rel in SKIP or f.endswith(('.pyc', '.pid', '.log')):
                continue
            z.write(os.path.join(root, f), 'Family Dashboard/' + rel)
    z.writestr('Family Dashboard/WHATSNEW.txt', notes + '\n')
sha = hashlib.sha256(open(zp, 'rb').read()).hexdigest()
man = {"version": ver,
       "url": "https://raw.githubusercontent.com/Jcfiddle12/family-dashboard/%s/builds/%s" % (branch, name),
       "sha256": sha, "notes": notes}
json.dump(man, open(os.path.join(repo, 'manifest.json'), 'w'), indent=2)
print(name, sha)
