"""Runs every check: the code, the server tests, the browser tests and the Spanish texts.
Run from anywhere:  python3 tests/run_all.py
Stops with an error if anything fails. Only testing needs anything extra: pyflakes, Node.js and Playwright."""
import glob
import importlib.util
import os
import shutil
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")


def run(command):
    """The program's output is shown as it comes, so a slow test doesn't look stuck."""
    return subprocess.run(command, cwd=REPO, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1")).returncode == 0


def python_code():
    if importlib.util.find_spec("pyflakes") is None:
        print("pyflakes is missing. Install it with:  python3 -m pip install pyflakes")
        return False
    return run([sys.executable, "-m", "pyflakes", "server.py", "make_release.py"] + sorted(glob.glob(os.path.join(REPO, "tests", "*.py"))))


def node(*args):
    if not NODE:
        print("Node.js is missing. Install it from nodejs.org.")
        return False
    return run([NODE] + list(args))


def script_code():
    files = sorted(glob.glob(os.path.join(REPO, "js", "*.js")) + glob.glob(os.path.join(REPO, "tests", "*.js")))
    return all([node("--check", f) for f in files])  # a list, so every bad file is named


def browser_tests():
    if NODE and subprocess.run([NODE, "-e", "require('playwright')"], cwd=os.path.join(REPO, "tests"), capture_output=True).returncode:
        print("Playwright is missing. Install it with:  npm install playwright && npx playwright install chromium")
        return False
    return all([node(os.path.join("tests", f)) for f in ("test_browser.js", "test_browser_security.js")])


CHECKS = [
    ("Python code", python_code),
    ("JavaScript code", script_code),
    ("Spanish texts", lambda: node(os.path.join("tests", "check_spanish.js"))),
    ("Server tests", lambda: run([sys.executable, "-m", "unittest", "discover", "tests"])),
    ("Browser tests", browser_tests),
]


def main():
    results = []
    for name, check in CHECKS:
        print("\n== %s ==" % name, flush=True)
        began = time.time()
        results.append((name, check(), time.time() - began))
        sys.stdout.flush()
    print("\n== Summary ==")
    for name, ok, took in results:
        print("%-6s %s (%d s)" % ("ok" if ok else "FAILED", name, took))
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
