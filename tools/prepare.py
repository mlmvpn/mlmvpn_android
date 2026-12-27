#!/usr/bin/env python3
"""Stage 1: make the fork buildable without Gereh (arm64 only). Run from the repo root in CI."""
import hashlib, json, os, subprocess, urllib.request

SOURCE = "c56b89f7"    # original 1.2.45 source commit
BINARIES = "87961aa3"  # newest commit that still carries the native cores (1.2.36)
REPO = os.environ.get("GITHUB_REPOSITORY", "Persianphoenix91/mlmvpn_android")

def git(*args):
    return subprocess.check_output(["git", *args])

def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)

# 1. source files that were deleted from the repository after the release
for path in git("diff", "--diff-filter=D", "--name-only", SOURCE, "HEAD", "--", "app/src/main").decode().splitlines():
    write(path, git("cat-file", "blob", f"{SOURCE}:{path}"))
    print("restored", path)

# 2. native cores from history
paths = ["app/libs/libv2ray.aar", "app/libs/psiphontunnel-2.0.39-ns.aar",
         "app/src/main/assets/geoip.dat", "app/src/main/assets/geosite.dat"]
paths += git("ls-tree", "-r", "--name-only", BINARIES, "app/src/main/jniLibs/arm64-v8a").decode().splitlines()
pointers = {}
for path in paths:
    data = git("cat-file", "blob", f"{BINARIES}:{path}")
    if data.startswith(b"version https://git-lfs"):
        fields = dict(line.split(" ", 1) for line in data.decode().splitlines())
        pointers[path] = {"oid": fields["oid"].split(":")[1], "size": int(fields["size"])}
    else:
        write(path, data)
        print("core", path, len(data))

# 3. large files stored in Git LFS
request = urllib.request.Request(
    f"https://github.com/{REPO}.git/info/lfs/objects/batch",
    data=json.dumps({"operation": "download", "transfers": ["basic"], "objects": list(pointers.values())}).encode(),
    headers={"Accept": "application/vnd.git-lfs+json", "Content-Type": "application/vnd.git-lfs+json"})
objects = {o["oid"]: o for o in json.load(urllib.request.urlopen(request))["objects"]}
for path, pointer in pointers.items():
    item = objects[pointer["oid"]]
    if "actions" not in item:
        raise SystemExit(f"cannot download {path}: {item.get('error')}")
    action = item["actions"]["download"]
    data = urllib.request.urlopen(urllib.request.Request(action["href"], headers=action.get("header", {}))).read()
    if hashlib.sha256(data).hexdigest() != pointer["oid"]:
        raise SystemExit(f"checksum mismatch: {path}")
    write(path, data)
    print("core", path, len(data))

# 4. remove Gereh and fix build settings
subprocess.check_call(["git", "apply", "--whitespace=nowarn", "tools/remove-gereh.patch"])
print("Gereh removed")
