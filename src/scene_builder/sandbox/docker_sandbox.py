"""Sandbox for macOS and Windows (and Linux), made with Docker or a compatible program."""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from pathlib import Path

from .sandbox_interface import WORKER, Sandbox, SandboxUnavailable

IMAGE = "scene-builder-sandbox:1"
KEEP = ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "XDG_RUNTIME_DIR",
        "SYSTEMROOT", "USERPROFILE", "PROGRAMFILES", "APPDATA", "LOCALAPPDATA")  # fmt: skip


class DockerSandbox(Sandbox):
    name = "docker"

    def __init__(self) -> None:
        program = shutil.which("docker") or shutil.which("podman")
        if not program:
            raise SandboxUnavailable("Docker is not installed")
        self.program = program
        self.container = ""
        if self._quiet("info").returncode != 0:
            raise SandboxUnavailable("Docker is installed but not running")
        if self._quiet("image", "inspect", IMAGE).returncode != 0:
            raise SandboxUnavailable("the sandbox image is missing: run `scene-builder setup-docker` once")

    def _quiet(self, *words: str) -> subprocess.CompletedProcess[bytes]:
        try:
            return subprocess.run([self.program, *words], capture_output=True, timeout=30, env=self.environment())
        except (OSError, subprocess.TimeoutExpired) as error:
            raise SandboxUnavailable(f"Docker does not answer: {error}") from error

    def environment(self) -> dict[str, str]:
        """Docker's own settings only. They reach the docker command, not the container."""
        return {k: os.environ[k] for k in KEEP if k in os.environ}

    def command(self) -> list[str]:
        self.container = f"scene-builder-{uuid.uuid4().hex[:12]}"
        return [
            self.program, "run", "--rm", "-i", "--name", self.container, "--network", "none", "--read-only",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "65534:65534",
            "--pids-limit", "128", "--memory", "2g", "--memory-swap", "2g", "--cpus", "2",
            "--tmpfs", "/tmp:size=64m,mode=1777", "--tmpfs", "/job:size=64m,mode=1777", IMAGE,
        ]  # fmt: skip

    def stop(self) -> None:
        if self.container:
            subprocess.Popen(  # noqa: S603 - not waited for, because the container may already be gone
                [self.program, "rm", "--force", self.container],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.environment(), start_new_session=True,
            )  # fmt: skip


def build_image() -> int:
    """Builds the sandbox image once. Needs the internet."""
    program = shutil.which("docker") or shutil.which("podman")
    if not program:
        raise SandboxUnavailable("Docker is not installed")
    folder = Path(WORKER).parent
    return subprocess.run([program, "build", "-t", IMAGE, "-f", str(folder / "Dockerfile"), str(folder)]).returncode
