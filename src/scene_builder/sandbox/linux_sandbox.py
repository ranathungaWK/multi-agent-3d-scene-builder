"""Sandbox for Linux, made with bubblewrap."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from .sandbox_interface import WORKER, Sandbox, SandboxUnavailable

SPACE = str(64 * 1024**2)


class LinuxSandbox(Sandbox):
    name = "bubblewrap"

    def __init__(self) -> None:
        program = shutil.which("bwrap")
        if sys.platform != "linux" or not program:
            raise SandboxUnavailable("bubblewrap is not installed")
        self.program = program

    def command(self) -> list[str]:
        python = Path(sys.executable).resolve()
        needed = {str(Path(sys.base_prefix).resolve()), str(Path(sys.prefix).resolve())}
        folders: list[str] = []
        for folder in ("/usr", "/lib", "/lib64", "/bin", "/etc/ld.so.cache", "/etc/fonts"):
            if os.path.islink(folder):
                folders += ["--symlink", os.readlink(folder), folder]
            elif os.path.exists(folder):
                folders += ["--ro-bind", folder, folder]
        for folder in sorted(needed):
            if not folder.startswith("/usr/"):
                folders += ["--ro-bind", folder, folder]
        packages = Path(sys.prefix) / "lib" / f"python{sys.version_info[0]}.{sys.version_info[1]}" / "site-packages"
        return [
            self.program, "--unshare-all", "--unshare-user", "--disable-userns", "--die-with-parent", "--new-session",
            "--uid", "65534", "--gid", "65534", "--cap-drop", "ALL", "--hostname", "sandbox",
            # The empty /tmp comes first, so that a project that lies in /tmp stays visible.
            "--size", SPACE, "--tmpfs", "/tmp", *folders,
            "--ro-bind", str(WORKER), "/worker.py", "--proc", "/proc", "--dev", "/dev",
            "--size", SPACE, "--tmpfs", "/job", "--remount-ro", "/",
            "--chdir", "/job", "--clearenv", "--setenv", "HOME", "/job", "--setenv", "PYTHONPATH", str(packages),
            "--setenv", "PYTHONDONTWRITEBYTECODE", "1", "--setenv", "OMP_NUM_THREADS", "2",
            str(python), "-s", "/worker.py",
        ]  # fmt: skip
