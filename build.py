#!/usr/bin/env python3
"""Build the kathavan-api release artefact.

Usage (from the repository root):

    python build.py

Output:

    dist/kathavan-api-<version>.tar.gz

The servers unpack this file into /opt/kathavan-api/releases/<version>/ and the
deploy script points /opt/kathavan-api/current at it.
"""
import compileall
import datetime
import getpass
import hashlib
import json
import os
import platform
import shutil
import sys
import tarfile
import uuid

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, "dist")
STAGING = os.path.join(ROOT, "build", "staging")
SKIP_DIRS = {".git", "dist", "build"}
TIDY_EXTENSIONS = {".html", ".css", ".js"}


def read_version():
    with open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as f:
        return f.read().strip()


def syntax_check():
    # Fail early if any module has a syntax error.
    ok = compileall.compile_dir(os.path.join(ROOT, "src"), quiet=1)
    if not ok:
        sys.exit("build: syntax errors found, stopping")


def collect_files():
    found = set()
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            found.add(os.path.relpath(os.path.join(dirpath, name), ROOT))
    # Sorted so the order is the same on every run and operating system.
    return sorted(found, key=lambda rel: rel.replace(os.sep, "/"))


def stage(files):
    if os.path.exists(STAGING):
        shutil.rmtree(STAGING)
    for rel in files:
        src = os.path.join(ROOT, rel)
        dst = os.path.join(STAGING, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.splitext(rel)[1] in TIDY_EXTENSIONS:
            # Tidy front-end files: drop trailing spaces at the end of lines.
            with open(src, encoding="utf-8") as fin, open(dst, "w", encoding="utf-8") as fout:
                for line in fin:
                    fout.write(line.rstrip() + "\n")
        else:
            shutil.copy2(src, dst)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_metadata(version, files):
    info = {
        "name": "kathavan-api",
        "version": version,
        "built_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "build_id": str(uuid.uuid4()),
        "builder": f"{getpass.getuser()}@{platform.node()}",
        "python": sys.version,
        "source_root": ROOT,
    }
    with open(os.path.join(STAGING, "BUILD-INFO.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
    manifest = {"files": {rel: sha256_of(os.path.join(STAGING, rel)) for rel in files}}
    with open(os.path.join(STAGING, "MANIFEST.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)


def make_tarball(version, files):
    os.makedirs(DIST, exist_ok=True)
    prefix = f"kathavan-api-{version}"
    out = os.path.join(DIST, prefix + ".tar.gz")
    with tarfile.open(out, "w:gz") as tar:
        for rel in list(files) + ["BUILD-INFO.json", "MANIFEST.json"]:
            tar.add(os.path.join(STAGING, rel), arcname=os.path.join(prefix, rel))
    return out


def main():
    version = read_version()
    syntax_check()
    files = collect_files()
    stage(files)
    write_metadata(version, files)
    out = make_tarball(version, files)
    print(f"built {os.path.relpath(out, ROOT)}")
    print(f"sha256 {sha256_of(out)}")


if __name__ == "__main__":
    main()
