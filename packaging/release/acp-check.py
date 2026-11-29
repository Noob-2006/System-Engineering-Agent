#!/usr/bin/env python3
"""Check a CLI release archive the way the ACP Registry's validator does
(agentclientprotocol/registry .github/workflows/client.py, `--auth-check`): unpack it, start
`<cmd> acp` with a sandbox HOME and a minimal environment, send one `initialize` line and require
one JSON reply with a non-empty `authMethods` of type agent or terminal, within the timeout.

  acp-check.py <archive.zip|archive.tar.gz> [--timeout SECONDS]

Exit 0 = the registry would accept this archive's auth handshake.
"""
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import zipfile

INIT = {
    "jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {
        "protocolVersion": 1,
        "clientInfo": {"name": "ACP Registry Validator", "version": "1.0.0"},
        "clientCapabilities": {"terminal": True, "fs": {"readTextFile": True, "writeTextFile": True},
                               "_meta": {"terminal_output": True, "terminal-auth": True}},
    },
}


def main():
    args = sys.argv[1:]
    timeout = 120
    if "--timeout" in args:
        i = args.index("--timeout")
        timeout = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1:
        sys.exit(__doc__)
    archive = args[0]
    tmp = tempfile.mkdtemp(prefix="seagent-acp-check-")
    try:
        x = os.path.join(tmp, "x")
        if archive.endswith(".zip"):
            with zipfile.ZipFile(archive) as z:
                z.extractall(x)
        else:
            with tarfile.open(archive) as t:
                t.extractall(x)
        exe = os.path.join(x, "bin", "seagent.exe" if os.name == "nt" else "seagent")
        if os.name != "nt":
            os.chmod(exe, 0o755)
        home = os.path.join(tmp, "auth-home")
        os.makedirs(home)
        keep = ("PATH", "TMP", "TEMP", "TMPDIR", "SYSTEMROOT", "SystemRoot", "COMSPEC", "PATHEXT", "WINDIR")
        env = {k: v for k, v in os.environ.items() if k in keep}
        env.update(HOME=home, USERPROFILE=home, TERM="dumb")
        p = subprocess.Popen([exe, "acp"], cwd=x, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        p.stdin.write((json.dumps(INIT) + "\n").encode())
        p.stdin.flush()
        line = []
        t = threading.Thread(target=lambda: line.append(p.stdout.readline()))
        t.start()
        t.join(timeout)
        p.kill()
        err = p.stderr.read().decode(errors="replace")[-2000:]
        if not line or not line[0]:
            sys.exit(f"acp-check: no reply to initialize within {timeout}s\nstderr: {err}")
        try:
            r = json.loads(line[0])
        except ValueError:
            sys.exit(f"acp-check: stdout is not JSON (ACP spec violation): {line[0][:500]!r}")
        if "error" in r:
            sys.exit(f"acp-check: initialize failed: {r['error']}")
        methods = r.get("result", {}).get("authMethods") or []
        kinds = [m.get("type", "agent") for m in methods]
        if not any(k in ("agent", "terminal") for k in kinds):
            sys.exit(f"acp-check: no agent/terminal authMethods: {methods}")
        print(f"acp-check: OK {r['result'].get('agentInfo', {}).get('version')} authMethods={[m.get('id') + ':' + k for m, k in zip(methods, kinds)]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
