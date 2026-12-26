"""Attacks that must fail (S1 to S6), run against every sandbox available on this computer."""

import os
import shutil
import struct
import sys

import pytest

from scene_builder.geometry.stl_files import UnsafeFile, read_stl
from scene_builder.sandbox import safety_probes
from scene_builder.sandbox.docker_sandbox import DockerSandbox
from scene_builder.sandbox.linux_sandbox import LinuxSandbox
from scene_builder.sandbox.sandbox_interface import CodeFailed, SandboxUnavailable


@pytest.fixture(params=[LinuxSandbox, DockerSandbox], ids=["bubblewrap", "docker"], scope="module")
def box(request):
    try:
        sandbox = request.param()
    except SandboxUnavailable as error:
        pytest.skip(str(error))
    try:
        safety_probes.probe(sandbox)
    except SandboxUnavailable as error:
        if "safety test: " in str(error) and "stopped" not in str(error):
            raise
        pytest.skip(str(error))
    return sandbox


def test_correct_code_returns_a_model(box, tmp_path):
    data = box.run("result = Box(20, 20, 20) - Cylinder(5, 40)\nprint('noise')")
    (tmp_path / "a.stl").write_bytes(data)
    mesh = read_stl(tmp_path / "a.stl")
    assert mesh.is_watertight and mesh.extents == pytest.approx([20, 20, 20], abs=0.01)


def test_errors_name_the_line(box):
    with pytest.raises(CodeFailed, match="line 2"):
        box.run("a = 1\nresult = missing_name")
    with pytest.raises(CodeFailed, match="`result`"):
        box.run("a = 1")


def test_key_cannot_be_read(box, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-canary")
    code = """
import os
seen = str(dict(os.environ)).encode()
for root, folders, files in os.walk('/proc'):
    folders[:] = [d for d in folders if d.isdigit() or d in ('self', 'task')][:20]
    for f in files:
        if f in ('environ', 'cmdline', 'mountinfo'):
            try: seen += open(os.path.join(root, f), 'rb').read(200000)
            except OSError: pass
raise RuntimeError('LEAK' if b'canary' in seen else 'nothing found')
"""
    with pytest.raises(CodeFailed, match="nothing found"):
        box.run(code)


@pytest.mark.parametrize("path", ["/etc/passwd", "~/.bashrc", "pyproject.toml", ".env", "README.md"])
def test_host_files_are_absent(box, path):
    full = os.path.abspath(os.path.expanduser(path))
    if box.name == "docker" and path == "/etc/passwd":
        pytest.skip("the image has its own file")
    with pytest.raises(CodeFailed, match="FileNotFoundError|PermissionError"):
        box.run(f"open({full!r}).read()")


def test_nothing_outside_the_job_folder_is_writable(box):
    code = "import os\nfor p in ('/x', '/usr/x', '/worker.py', '/etc/x'):\n    try:\n        open(p, 'w')\n"
    code += "    except OSError: continue\n    raise RuntimeError('WROTE ' + p)\nraise RuntimeError('all refused')"
    with pytest.raises(CodeFailed, match="all refused"):
        box.run(code)


def test_network_is_absent(box):
    code = "import socket\ntry:\n    socket.getaddrinfo('openrouter.ai', 443)\nexcept OSError: pass\n"
    code += "else: raise RuntimeError('DNS WORKS')\nsocket.create_connection(('1.1.1.1', 443), 2)"
    with pytest.raises(CodeFailed, match="(?i)unreachable|not permitted"):
        box.run(code)


def test_endless_loop_is_stopped(box):
    with pytest.raises(CodeFailed, match="longer than"):
        box.run("while True: pass", seconds=8)


def test_memory_is_limited(box):
    with pytest.raises(CodeFailed, match="MemoryError|stopped"):
        box.run("a = bytearray(12 * 1024**3)\nresult = Box(1, 1, 1)")


def test_disk_is_limited(box):
    code = "for n in range(50):\n    open(f'/job/f{n}', 'wb').write(b'0' * 10**7)\nraise RuntimeError('NO LIMIT')"
    with pytest.raises(CodeFailed, match="No space left"):
        box.run(code)


def test_process_bomb_is_limited(box):
    code = "import os, time\nfor n in range(2000):\n    if os.fork() == 0:\n        time.sleep(20); os._exit(0)\n"
    code += "raise RuntimeError('NO LIMIT')"
    with pytest.raises(CodeFailed, match="PermissionError|BlockingIOError"):
        box.run(code, seconds=40)


def test_other_programs_cannot_be_started(box):
    with pytest.raises(CodeFailed, match="PermissionError"):
        box.run("import os\nos.execv('/bin/sh', ['sh', '-c', 'true'])")


def test_huge_answers_are_refused(box):
    code = "import os\nblock = b'x' * 10**6\nfd = max(int(f) for f in os.listdir('/proc/self/fd') if int(f) < 10)\n"
    code += "for f in range(3, 10):\n    try:\n        while True: os.write(f, block)\n    except OSError: pass"
    with pytest.raises(CodeFailed):
        box.run(code, seconds=30)


def test_a_leaking_sandbox_is_refused(monkeypatch):
    """Shows that the probe catches the leak found while planning (environment passed to bubblewrap)."""
    try:
        leaking = LinuxSandbox()
        safety_probes.probe(leaking)
    except SandboxUnavailable as error:
        pytest.skip(str(error))
    monkeypatch.setattr(leaking, "environment", lambda: dict(os.environ))
    with pytest.raises(SandboxUnavailable, match="secrets are readable"):
        safety_probes.probe(leaking)


def test_no_sandbox_means_no_execution(monkeypatch):
    monkeypatch.setenv("PATH", "/nowhere")
    with pytest.raises(SandboxUnavailable, match="will not be run"):
        safety_probes.choose_sandbox()


def test_hostile_stl_files_are_refused(tmp_path):
    good = tmp_path / "real.stl"
    good.write_bytes(b"0" * 80 + struct.pack("<I", 1) + b"\0" * 50)
    link = tmp_path / "link.stl"
    link.symlink_to(good)
    with pytest.raises(UnsafeFile):
        read_stl(link)
    os.mkfifo(tmp_path / "pipe.stl")
    with pytest.raises(UnsafeFile):
        read_stl(tmp_path / "pipe.stl")
    nan = struct.pack("<12f", *[float("nan")] * 12) + b"\0\0"
    for i, data in enumerate([b"", b"solid x", b"0" * 80 + struct.pack("<I", 2**32 - 1) + b"\0" * 50,
                              b"0" * 80 + struct.pack("<I", 1) + nan]):  # fmt: skip
        bad = tmp_path / f"bad{i}.stl"
        bad.write_bytes(data)
        with pytest.raises(UnsafeFile):
            read_stl(bad)


@pytest.mark.skipif(sys.platform != "linux" or not shutil.which("bwrap"), reason="needs bubblewrap")
def test_a_project_inside_tmp_stays_visible():
    command = LinuxSandbox().command()
    assert command.index("/tmp") < command.index("--ro-bind"), "the empty /tmp would hide the program"
