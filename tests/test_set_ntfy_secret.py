#!/usr/bin/env python3
"""Tests for scripts/set-ntfy-secret.sh. Standard library only; needs bash.

Run from anywhere:  python3 tests/test_set_ntfy_secret.py

Each case runs the script in a pseudo-terminal (it reads from /dev/tty) with a
stub `gh` on PATH, types dummy answers, and checks that the stub received the
expected secret URL on stdin and that neither the topic nor the token appears
in the terminal output or in any trace output, including when shell tracing is
inherited from the caller.
"""
import base64
import os
import pty
import select
import stat
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "set-ntfy-secret.sh")
SERVER = "https://ntfy.example/"
TOPIC = "dummytopic7Qx"
TOKEN = "tk_dummytoken42Zr"
AUTH = base64.urlsafe_b64encode(f"Bearer {TOKEN}".encode()).decode().rstrip("=")
SECRETS = [TOPIC, TOKEN, AUTH]


def run(tmp, argv, env_extra, answers):
    out_file = os.path.join(tmp, "gh-stdin.txt")
    if os.path.exists(out_file):
        os.remove(out_file)
    pid, fd = pty.fork()
    if pid == 0:
        env = dict(os.environ)
        env["PATH"] = os.path.join(tmp, "bin") + os.pathsep + env["PATH"]
        env["GH_STUB_OUT"] = out_file
        env.update(env_extra)
        os.chdir(tmp)
        os.execvpe(argv[0], argv, env)
    output = b""

    def drain(seconds):
        nonlocal output
        end = time.time() + seconds
        while time.time() < end:
            ready, _, _ = select.select([fd], [], [], 0.05)
            if ready:
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    return
                if not chunk:
                    return
                output += chunk

    for answer in answers:
        drain(0.4)
        os.write(fd, (answer + "\n").encode())
    drain(1.5)
    _, status = os.waitpid(pid, 0)
    os.close(fd)
    received = open(out_file).read() if os.path.exists(out_file) else None
    return os.waitstatus_to_exitcode(status), output.decode(errors="replace"), received


def main():
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        os.mkdir(os.path.join(tmp, "bin"))
        gh = os.path.join(tmp, "bin", "gh")
        with open(gh, "w") as f:
            f.write('#!/bin/sh\n{ echo "args: $*"; cat; } > "$GH_STUB_OUT"\n')
        os.chmod(gh, os.stat(gh).st_mode | stat.S_IXUSR)
        trace_file = os.path.join(tmp, "trace.txt")
        expected = (
            "args: secret set NOTIFICATION_CUSTOM_WEBHOOK_URL --repo basherpa/factory-status\n"
            f"https://ntfy.example/{TOPIC}?title=Upptime&tags=warning&auth={AUTH}"
        )
        answers = [SERVER, TOPIC, TOKEN]
        cases = [
            ("plain", ["bash", SCRIPT], {}),
            ("bash -x", ["bash", "-x", SCRIPT], {}),
            ("exported SHELLOPTS=xtrace", ["bash", SCRIPT], {"SHELLOPTS": "xtrace"}),
            (
                "parent set -x with exported SHELLOPTS",
                ["bash", "-c", 'set -x; export SHELLOPTS; bash "$0"', SCRIPT],
                {},
            ),
            (
                "BASH_XTRACEFD to a file",
                ["bash", "-c", 'exec 9>"$1"; BASH_XTRACEFD=9 bash -x "$0"', SCRIPT, trace_file],
                {},
            ),
        ]
        for name, argv, env_extra in cases:
            code, output, received = run(tmp, argv, env_extra, answers)
            traced = open(trace_file).read() if os.path.exists(trace_file) else ""
            leaked = [s for s in SECRETS if s in output or s in traced]
            if code != 0:
                failures.append(f"{name}: exit {code}\n{output}")
            elif received != expected:
                failures.append(f"{name}: gh received {received!r}")
            elif leaked:
                failures.append(f"{name}: secret visible in output or trace")
            else:
                print(f"ok - {name}")
        code, _, received = run(tmp, ["bash", SCRIPT], {}, ["http://ntfy.example", TOPIC, TOKEN])
        if code == 0 or received is not None:
            failures.append("non-https server: should stop before gh")
        else:
            print("ok - non-https server stops before gh")
        code, _, received = run(tmp, ["bash", SCRIPT], {}, [SERVER, "", ""])
        if code == 0 or received is not None:
            failures.append("empty topic: should stop before gh")
        else:
            print("ok - empty topic stops before gh")
    for failure in failures:
        print(f"FAIL - {failure}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
