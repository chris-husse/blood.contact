"""The jobs of the pipeline, made from what the repository has: one line of JSON for the matrix of pull-request.yml.

Run from the root: python3 -I .github/ci/jobs.py. An empty list is an error: nothing may be tested less in silence.
"""
import json
import re
import subprocess
import sys
from pathlib import Path


def lines(*command):
    found = subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True).stdout.splitlines()
    if not found:
        sys.exit(f"jobs: `{' '.join(command)}` lists nothing")
    return found


parts = lines("omc/bin/verify", "--list")
ports = lines("just", "ports")
# Crates that are imported by name: `blood` makes their bridge.
imports = sorted(path.name for path in Path("tests/imports").glob("*") if path.is_dir())
examples = lines("just", "examples")
for name in ports + imports + examples:
    # Names of folders, which anyone can choose in a pull request.
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        sys.exit(f"jobs: `{name}` is no name of a crate or an example: only letters, digits, `_` and `-`")
for name in imports:
    if name in ports:
        sys.exit(f"jobs: `{name}` is in `just ports` and in tests/imports/. A crate has one of them")
for name in examples:
    tested = subprocess.run(["just", "_tested", name], stdout=subprocess.PIPE, text=True)
    if tested.returncode:
        sys.exit(f"jobs: {tested.stdout.strip()}")

jobs = [("check", "just check")]
jobs += [(f"verify: {part}", f"omc/bin/verify --part {part}") for part in parts]
jobs += [(f"crate: {name}", f"just port {name}") for name in ports]
jobs += [(f"crate: {name}", f"just import {name}") for name in imports]
jobs += [(f"example: {name}", f"just example {name}") for name in examples]
matrix = [{"name": name, "command": command} for name, command in jobs]
# It also has packages of Ubuntu of its own, an X display with Mesa's software renderer, and leaves what it has built as an artifact.
browser = {"packages": "xvfb libgl1-mesa-dri", "keeps": "landing_page/dist"}
matrix.append({"name": "site", "command": "just site", **browser})
print(json.dumps(matrix))
