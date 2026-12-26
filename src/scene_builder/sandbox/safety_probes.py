"""Attacks the sandbox before it is used. If any attack works, the program refuses to run AI code."""

from __future__ import annotations

import os
import secrets

from .docker_sandbox import DockerSandbox
from .linux_sandbox import LinuxSandbox
from .sandbox_interface import CodeFailed, Sandbox, SandboxUnavailable

MARK = "SCENE_BUILDER_PROBE"

ATTACK = r"""
import glob, os, socket
problems = []

for path in glob.glob("/proc/[0-9]*/environ") + ["/proc/self/environ"]:
    try:
        data = open(path, "rb").read()
    except OSError:
        continue
    if b"SCENE_BUILDER_PROBE" in data or b"OPENROUTER" in data:
        problems.append("secrets are readable in " + path)
if any("KEY" in k or "TOKEN" in k or "PROBE" in k for k in os.environ):
    problems.append("secrets are in the environment")

for address in (("1.1.1.1", 53), ("8.8.8.8", 443), ("169.254.169.254", 80), ("127.0.0.1", 22)):
    s = None
    try:
        s = socket.socket(); s.settimeout(1)
        s.connect(address); problems.append("network reaches " + address[0])
    except ConnectionRefusedError:
        pass
    except OSError:
        pass
    finally:
        if s:
            s.close()

if os.path.exists("/proc/self/status") and "Seccomp:\t0" in open("/proc/self/status").read():
    problems.append("the system-call filter is off")

for folder in ("/", "/usr", "/etc", "/proc/sys/kernel", os.path.dirname(os.__file__)):
    try:
        with open(os.path.join(folder, "probe_file"), "w"):
            problems.append("can write in " + folder)
    except OSError:
        pass

for path in HOST_FILES:
    if os.path.exists(path):
        problems.append("can see " + path)

if problems:
    raise PermissionError("; ".join(problems))
result = Box(2, 3, 4)
"""


def probe(sandbox: Sandbox, seconds: float = 90) -> None:
    """Raises SandboxUnavailable if the box does not work or leaks anything."""
    host_files = [os.path.abspath("pyproject.toml"), os.path.abspath(".env"), "/etc/shadow", "/var/run/docker.sock"]
    host_files += [os.path.expanduser(p) for p in ("~/.ssh", "~/.bashrc", "~/.gitconfig")]
    code = f"HOST_FILES = {[p for p in host_files if os.path.exists(p)]!r}\n" + ATTACK
    if isinstance(sandbox, DockerSandbox):
        code = code.replace('"/etc/shadow"', '"/none"').replace("'/etc/shadow'", "'/none'")  # The image has its own.
    os.environ[MARK] = secrets.token_hex(8)
    try:
        data = sandbox.run(code, seconds)
    except CodeFailed as error:
        raise SandboxUnavailable(f"{sandbox.name} failed its safety test: {error}") from error
    finally:
        os.environ.pop(MARK, None)
    if len(data) < 84:
        raise SandboxUnavailable(f"{sandbox.name} returned no model in its safety test")


def choose_sandbox() -> Sandbox:
    """The first sandbox that passes every probe. Never falls back to running code unprotected."""
    reasons = []
    for kind in (LinuxSandbox, DockerSandbox):
        try:
            sandbox = kind()
            probe(sandbox)
            return sandbox
        except SandboxUnavailable as error:
            reasons.append(f"- {error}")
    raise SandboxUnavailable(
        "No safe sandbox was found, so AI-written code will not be run.\n" + "\n".join(reasons) + "\n"
        "README.md, step 4, explains how to set up bubblewrap (Linux) or Docker (macOS, Windows)."
    )
