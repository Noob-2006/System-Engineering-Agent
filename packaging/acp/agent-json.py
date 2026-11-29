#!/usr/bin/env python3
"""The ACP Registry entry (agentclientprotocol/registry, `seagent/agent.json`) for one release.

  agent-json.py <version X.Y.Z> <SHA256SUMS> <SHA256SUMS-app.txt> [--repo OWNER/NAME] > agent.json

Each platform points at the CLI archive of that release with its sha256 (Linux: the tarballs
release.yml builds; Windows/macOS: the archives desktop.yml builds) and runs `seagent acp`.
The registry's own hourly job bumps later GitHub releases; this is for the first submission and
for checking. `icon.svg` next to this file is the entry's icon.
"""
import json
import re
import sys

PLATFORMS = {
    "darwin-aarch64": "seagent-aarch64-apple-darwin.tar.gz",
    "darwin-x86_64": "seagent-x86_64-apple-darwin.tar.gz",
    "linux-aarch64": "seagent-aarch64-unknown-linux-gnu.tar.gz",
    "linux-x86_64": "seagent-x86_64-unknown-linux-gnu.tar.gz",
    "linux-aarch64-musl": "seagent-aarch64-unknown-linux-musl.tar.gz",
    "linux-x86_64-musl": "seagent-x86_64-unknown-linux-musl.tar.gz",
    "windows-x86_64": "seagent-x86_64-pc-windows-msvc.zip",
}


def sums(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^([0-9a-f]{64}) [ *]?(?:\./)?(\S+)$", line.strip())
        if m:
            out[m[2]] = m[1]
    return out


def main():
    args = sys.argv[1:]
    repo = "Noob-2006/System-Engineering-Agent"
    if "--repo" in args:
        i = args.index("--repo")
        repo = args[i + 1]
        del args[i:i + 2]
    if len(args) != 3:
        sys.exit(__doc__)
    version, *files = args
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        sys.exit(f"agent-json.py: the registry wants X.Y.Z, not {version!r}")
    known = {}
    for f in files:
        known.update(sums(f))
    binary = {}
    for plat, name in PLATFORMS.items():
        if name not in known:
            sys.exit(f"agent-json.py: {name} is not in the checksum files")
        exe = "./bin/seagent.exe" if plat.startswith("windows") else "./bin/seagent"
        binary[plat] = {
            "archive": f"https://github.com/{repo}/releases/download/v{version}/{name}",
            "cmd": exe,
            "args": ["acp"],
            "sha256": known[name],
        }
    entry = {
        "id": "seagent",
        "name": "SE Agent",
        "version": version,
        "description": "Self-hosted AI agent in one Rust binary: any model, approval gates, sandboxed tools, built-in desktop VM",
        "repository": f"https://github.com/{repo}",
        "website": f"https://github.com/{repo}",
        "authors": ["The SE Agent Authors"],
        "license": "Apache-2.0",
        "license_url": f"https://github.com/{repo}/blob/main/LICENSE",
        "distribution": {"binary": binary},
    }
    json.dump(entry, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
