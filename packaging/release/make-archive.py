#!/usr/bin/env python3
"""One CLI release archive for any OS: the same layout as make-tarball.sh, written by Python so it
also runs on the Windows and macOS runners (BSD install/tar, no GNU tar there).

  make-archive.py <triple> <seagent-binary> <out.zip|out.tar.gz>

Layout (a prefix; `seagent` finds share/seagent through <exe>/../share/seagent):
  bin/seagent[.exe]
  share/seagent/{skills,optional-skills,…}, share/seagent/{vm,sandbox-browser,systemd}/…, TARGET
  share/doc/seagent/{README.md,LICENSE,THIRD_PARTY_NOTICES.md}

These are what the ACP Registry downloads (installers are not allowed there) and what people who
want only the command line on Windows/macOS unpack. Deterministic: sorted entries, fixed mtime
(SOURCE_DATE_EPOCH, default = HEAD commit time), fixed modes, gzip without a name/time.
"""
import gzip
import io
import os
import subprocess
import sys
import tarfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def epoch():
    if os.environ.get("SOURCE_DATE_EPOCH"):
        return int(os.environ["SOURCE_DATE_EPOCH"])
    try:
        return int(subprocess.check_output(["git", "-C", ROOT, "log", "-1", "--format=%ct"], text=True).strip())
    except (OSError, subprocess.CalledProcessError, ValueError):
        return 315532800  # 1980-01-01, the earliest time a zip can hold


def git_exec():
    """Files git records as executable (100755): a Windows checkout has no exec bits to read."""
    try:
        out = subprocess.check_output(["git", "-C", ROOT, "ls-files", "-s"], text=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return {os.path.normcase(os.path.join(ROOT, l.split("\t", 1)[1])) for l in out.splitlines() if l.startswith("100755")}


EXEC = git_exec()


def is_exec(p):
    return os.path.normcase(os.path.abspath(p)) in EXEC if EXEC is not None else os.access(p, os.X_OK)


def walk(src, dst):
    """(archive path, file path, executable) for every file under src, placed under dst."""
    out = []
    for d, dirs, files in os.walk(src):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(d, f)
            out.append((dst + "/" + os.path.relpath(p, src).replace(os.sep, "/"), p, is_exec(p)))
    return out


def entries(triple, binary):
    exe = ".exe" if "windows" in triple else ""
    e = [("bin/seagent" + exe, binary, True)]
    S = "share/seagent"
    e += walk(os.path.join(ROOT, "share"), S)
    vm = os.path.join(ROOT, "packaging", "vm")
    e += [(f"{S}/vm/build-image.sh", os.path.join(vm, "build-image.sh"), True),
          (f"{S}/vm/README.md", os.path.join(vm, "README.md"), False),
          (f"{S}/vm/mkdisk.py", os.path.join(vm, "mkdisk.py"), True)]
    e += [(f"{S}/vm/kernel/{f}", os.path.join(vm, "kernel", f), False) for f in sorted(os.listdir(os.path.join(vm, "kernel"))) if f.endswith(".config")]
    e += walk(os.path.join(ROOT, "packaging", "sandbox-browser"), f"{S}/sandbox-browser")
    e += walk(os.path.join(ROOT, "packaging", "systemd"), f"{S}/systemd")
    for f in ("README.md", "LICENSE", "THIRD_PARTY_NOTICES.md"):
        if os.path.isfile(os.path.join(ROOT, f)):
            e.append((f"share/doc/seagent/{f}", os.path.join(ROOT, f), False))
    e.append((f"{S}/TARGET", (triple + "\n").encode(), False))
    return sorted(e, key=lambda x: x[0])


def data(src):
    if isinstance(src, bytes):
        return src
    with open(src, "rb") as f:
        return f.read()


def main():
    if len(sys.argv) != 4:
        sys.exit("usage: make-archive.py <triple> <seagent-binary> <out.zip|out.tar.gz>")
    triple, binary, out = sys.argv[1:]
    if not os.path.isfile(binary):
        sys.exit(f"make-archive.py: no such binary: {binary}")
    if not os.path.isdir(os.path.join(ROOT, "share", "skills")):
        sys.exit("make-archive.py: share/skills is missing; run from a full checkout")
    t = epoch()
    items = entries(triple, binary)
    dirs = sorted({a.rsplit("/", i)[0] for a, _, _ in items for i in range(1, a.count("/") + 1)})
    if out.endswith(".zip"):
        stamp = time.gmtime(max(t, 315532800))[:6]
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for d in dirs:
                zi = zipfile.ZipInfo(d + "/", stamp)
                zi.external_attr = (0o40755 << 16) | 0x10
                z.writestr(zi, b"")
            for a, p, x in items:
                zi = zipfile.ZipInfo(a, stamp)
                zi.external_attr = (0o100755 if x else 0o100644) << 16
                zi.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(zi, data(p))
    elif out.endswith((".tar.gz", ".tgz")):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
            def info(name, kind, mode, size=0):
                ti = tarfile.TarInfo(name)
                ti.type, ti.mode, ti.size, ti.mtime = kind, mode, size, t
                ti.uid = ti.gid = 0
                ti.uname = ti.gname = ""
                return ti
            for d in ["."] + ["./" + d for d in dirs]:
                tf.addfile(info(d, tarfile.DIRTYPE, 0o755))
            for a, p, x in items:
                b = data(p)
                tf.addfile(info("./" + a, tarfile.REGTYPE, 0o755 if x else 0o644, len(b)), io.BytesIO(b))
        with open(out, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, compresslevel=9, mtime=0) as g:
            g.write(buf.getvalue())
    else:
        sys.exit(f"make-archive.py: {out}: want .zip or .tar.gz")
    print(os.path.abspath(out))


if __name__ == "__main__":
    main()
