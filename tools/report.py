#!/usr/bin/env python3
"""On a failed build, publish the important lines of build.log as GitHub annotations."""
import re

try:
    lines = open("build.log", encoding="utf-8", errors="replace").read().splitlines()
except FileNotFoundError:
    lines = []

picked, seen = [], set()

def take(line):
    line = re.sub(r"(file://)?/home/runner/work/[^/]+/[^/]+/", "", line.rstrip())[:400]
    if line and line not in seen:
        seen.add(line)
        picked.append(line)

for i, line in enumerate(lines):
    if "What went wrong" in line:
        for following in lines[i:i + 25]:
            if following.startswith("* Try"):
                break
            take(following)
for line in lines:
    if line.startswith("e: ") or re.search(r"\berror:|^ERROR|Traceback|Error:|^cannot download|^checksum", line):
        take(line)
if not picked:
    for line in lines[-40:]:
        take(line)

chunks, current = [], ""
for line in picked:
    if current and len(current) + len(line) > 3500:
        chunks.append(current)
        current = ""
    current += line + "\n"
if current:
    chunks.append(current)

print(f"{len(picked)} important lines")
for number, chunk in enumerate(chunks[:9], 1):
    escaped = chunk.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::error title=build {number} of {len(chunks)}::{escaped}")
