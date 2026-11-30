#!/usr/bin/env python3
"""Package-manager manifests for one release, from its checksum files.

  pkg-manifests.py <version X.Y.Z> <SHA256SUMS> <SHA256SUMS-app.txt> <out-dir> [--repo OWNER/NAME]

Writes:
  winget/manifests/n/Noob-2006/SEAgent/<v>/Noob-2006.SEAgent{,.installer,.locale.en-US}.yaml
      → a PR to microsoft/winget-pkgs (the NSIS per-user installer; unsigned installers are allowed)
  scoop/seagent.json      → the `bucket/` of this repository (CLI zip; `scoop bucket add seagent <repo>`)
  homebrew/seagent.rb     → the `Formula/` of this repository (CLI archives, not the app: an
                            un-notarized cask is refused by Homebrew since 2026-09)
  aur/PKGBUILD, aur/.SRCINFO → the AUR package `seagent-bin` (Linux gnu tarballs)
"""
import os
import re
import sys

REPO = "Noob-2006/System-Engineering-Agent"
# One line each, in the style each package manager asks for (Homebrew and AUR: neutral, no
# package name, no comparisons).
DESC = "Self-hosted AI agent in one Rust binary: any model, approval gates, sandboxed tools"  # winget
DESC_SCOOP = "Self-hosted AI agent: any model, approval gates, sandboxed tools"
DESC_BREW = "Self-hosted AI agent with approval gates and sandboxed tools"
DESC_AUR = "Self-hosted AI agent with approval gates, sandboxed tools and a desktop VM (binary release)"


def sums(*paths):
    out = {}
    for p in paths:
        for line in open(p, encoding="utf-8"):
            m = re.match(r"^([0-9a-f]{64}) [ *]?(?:\./)?(\S+)$", line.strip())
            if m:
                out[m[2]] = m[1]
    return out


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(path)


def main():
    args = sys.argv[1:]
    repo = REPO
    if "--repo" in args:
        i = args.index("--repo")
        repo = args[i + 1]
        del args[i:i + 2]
    if len(args) != 4:
        sys.exit(__doc__)
    v, s1, s2, out = args
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", v):
        sys.exit(f"pkg-manifests.py: want X.Y.Z, not {v!r}")
    h = sums(s1, s2)
    rel = f"https://github.com/{repo}/releases/download/v{v}"

    def need(name):
        if name not in h:
            sys.exit(f"pkg-manifests.py: {name} is not in the checksum files")
        return h[name]

    # winget (schema 1.28): the NSIS installer, per-user, silent switches are NSIS defaults. A silent
    # install skips the optional display driver (its UAC prompt hung winget validation on 0.2.2,
    # whose winget manifest therefore points at the MSIs).
    nsis = f"SE-Agent_{v}_x64-setup.exe"
    wd = os.path.join(out, "winget", "manifests", "n", "Noob-2006", "SEAgent", v)
    head = "# yaml-language-server: $schema=https://aka.ms/winget-manifest.{kind}.1.28.0.schema.json\n\n"
    write(os.path.join(wd, "Noob-2006.SEAgent.yaml"), head.format(kind="version") + f"""PackageIdentifier: Noob-2006.SEAgent
PackageVersion: {v}
DefaultLocale: en-US
ManifestType: version
ManifestVersion: 1.28.0
""")
    write(os.path.join(wd, "Noob-2006.SEAgent.installer.yaml"), head.format(kind="installer") + f"""PackageIdentifier: Noob-2006.SEAgent
PackageVersion: {v}
InstallerType: nullsoft
Scope: user
UpgradeBehavior: install
Commands:
- seagent
ReleaseDate: {os.environ.get("RELEASE_DATE", "")}
Installers:
- Architecture: x64
  InstallerUrl: {rel}/{nsis}
  InstallerSha256: {need(nsis).upper()}
ManifestType: installer
ManifestVersion: 1.28.0
""".replace("ReleaseDate: \n", ""))
    write(os.path.join(wd, "Noob-2006.SEAgent.locale.en-US.yaml"), head.format(kind="defaultLocale") + f"""PackageIdentifier: Noob-2006.SEAgent
PackageVersion: {v}
PackageLocale: en-US
Publisher: The SE Agent Authors
PublisherUrl: https://github.com/Noob-2006
PublisherSupportUrl: https://github.com/{repo}/issues
PackageName: SE Agent
PackageUrl: https://github.com/{repo}
License: Apache-2.0
LicenseUrl: https://github.com/{repo}/blob/main/LICENSE
ShortDescription: "{DESC}"
Description: |-
  SE Agent (command `seagent`) is a self-hosted AI agent written in Rust. You give it work in
  plain language and it does it on your own machine; the model is a replaceable "brain". The
  desktop app starts a built-in Debian + Xfce VM as the agent's computer, with a live view you
  can take over. Alpha: installers are not code-signed yet.
Moniker: seagent
Tags:
- ai
- agent
- llm
- automation
- self-hosted
- rust
ReleaseNotesUrl: https://github.com/{repo}/releases/tag/v{v}
ManifestType: defaultLocale
ManifestVersion: 1.28.0
""")

    # Scoop: the CLI zip (bin\\seagent.exe finds ..\\share\\seagent).
    zipn = "seagent-x86_64-pc-windows-msvc.zip"
    write(os.path.join(out, "scoop", "seagent.json"), f"""{{
    "version": "{v}",
    "description": "{DESC_SCOOP}",
    "homepage": "https://github.com/{repo}",
    "license": "Apache-2.0",
    "architecture": {{
        "64bit": {{
            "url": "{rel}/{zipn}",
            "hash": "{need(zipn)}"
        }}
    }},
    "bin": "bin\\\\seagent.exe",
    "checkver": "github",
    "autoupdate": {{
        "architecture": {{
            "64bit": {{
                "url": "https://github.com/{repo}/releases/download/v$version/{zipn}"
            }}
        }},
        "hash": {{
            "url": "$baseurl/SHA256SUMS-app.txt"
        }}
    }}
}}
""")

    # Homebrew formula (CLI archives keep bin/ + share/ together under the keg).
    mac_a, mac_x = "seagent-aarch64-apple-darwin.tar.gz", "seagent-x86_64-apple-darwin.tar.gz"
    lin_a, lin_x = "seagent-aarch64-unknown-linux-gnu.tar.gz", "seagent-x86_64-unknown-linux-gnu.tar.gz"
    write(os.path.join(out, "homebrew", "seagent.rb"), f"""class Seagent < Formula
  desc "{DESC_BREW}"
  homepage "https://github.com/{repo}"
  version "{v}"
  license "Apache-2.0"

  on_macos do
    on_arm do
      url "{rel}/{mac_a}"
      sha256 "{need(mac_a)}"
    end
    on_intel do
      url "{rel}/{mac_x}"
      sha256 "{need(mac_x)}"
    end
  end
  on_linux do
    on_arm do
      url "{rel}/{lin_a}"
      sha256 "{need(lin_a)}"
    end
    on_intel do
      url "{rel}/{lin_x}"
      sha256 "{need(lin_x)}"
    end
  end

  def install
    # bin/seagent finds its skills and catalogs through ../share/seagent.
    prefix.install "bin", "share"
  end

  test do
    assert_match version.to_s, shell_output("#{{bin}}/seagent --version")
  end
end
""")

    # AUR seagent-bin.
    pkgrel = "1"
    write(os.path.join(out, "aur", "PKGBUILD"), f"""# Maintainer: The SE Agent Authors <https://github.com/{repo}>
pkgname=seagent-bin
pkgver={v}
pkgrel={pkgrel}
pkgdesc="{DESC_AUR}"
arch=('x86_64' 'aarch64')
url="https://github.com/{repo}"
license=('Apache-2.0')
provides=('seagent')
conflicts=('seagent')
options=('!strip' '!debug')
# Same file name every release: rename, so makepkg's source cache never serves an old one.
source_x86_64=("seagent-${{pkgver}}-x86_64.tar.gz::{rel.replace(v, '${pkgver}')}/{lin_x}")
source_aarch64=("seagent-${{pkgver}}-aarch64.tar.gz::{rel.replace(v, '${pkgver}')}/{lin_a}")
sha256sums_x86_64=('{need(lin_x)}')
sha256sums_aarch64=('{need(lin_a)}')

package() {{
  install -d "$pkgdir/usr"
  cp -a "$srcdir/bin" "$srcdir/share" "$pkgdir/usr/"
}}
""")
    write(os.path.join(out, "aur", ".SRCINFO"), f"""pkgbase = seagent-bin
\tpkgdesc = {DESC_AUR}
\tpkgver = {v}
\tpkgrel = {pkgrel}
\turl = https://github.com/{repo}
\tarch = x86_64
\tarch = aarch64
\tlicense = Apache-2.0
\tprovides = seagent
\tconflicts = seagent
\toptions = !strip
\toptions = !debug
\tsource_x86_64 = seagent-{v}-x86_64.tar.gz::{rel}/{lin_x}
\tsha256sums_x86_64 = {need(lin_x)}
\tsource_aarch64 = seagent-{v}-aarch64.tar.gz::{rel}/{lin_a}
\tsha256sums_aarch64 = {need(lin_a)}

pkgname = seagent-bin
""")


if __name__ == "__main__":
    main()
