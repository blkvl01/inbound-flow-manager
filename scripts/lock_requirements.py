"""A requirements-*.in fájlokból teljes, ellenőrzőösszeges requirements-*.txt listát készít.

Futtatás a projekt gyökeréből, a build Pythonjával:
    .build-venv\\Scripts\\python.exe scripts\\lock_requirements.py
A listák minden platform csomagfájljának lenyomatát tartalmazzák, mert a
felhős ellenőrzés Linuxon települ.
"""
import json
import pathlib
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
NAMES = ("requirements", "requirements-build")


def resolve(source):
    out = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--dry-run", "--ignore-installed", "--quiet",
         "--report", "-", "-r", str(source)],
        check=True, capture_output=True, encoding="utf-8").stdout
    return sorted((i["metadata"]["name"].lower(), i["metadata"]["version"]) for i in json.loads(out)["install"])


def hashes(name, version):
    with urllib.request.urlopen("https://pypi.org/pypi/%s/%s/json" % (name, version), timeout=30) as r:
        files = json.load(r)["urls"]
    return sorted(f["digests"]["sha256"] for f in files if not f["yanked"])


def main():
    for name in NAMES:
        lines = ["# Generált fájl: scripts/lock_requirements.py. Kézzel ne módosítsd, a %s.in-t írd át." % name]
        packages = resolve(ROOT / (name + ".in"))
        for package, version in packages:
            found = hashes(package, version)
            if not found:
                raise SystemExit("Nincs letölthető fájl: %s %s" % (package, version))
            lines.append("%s==%s \\" % (package, version))
            lines.append(" \\\n".join("    --hash=sha256:" + h for h in found))
        (ROOT / (name + ".txt")).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print("%s: %d csomag" % (name, len(packages)))


if __name__ == "__main__":
    main()
