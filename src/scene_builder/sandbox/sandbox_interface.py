"""What every sandbox must provide, plus the shared code that starts, limits and stops it."""

from __future__ import annotations

import os
import signal
import subprocess
import threading
from abc import ABC, abstractmethod
from pathlib import Path

MAX_ANSWER = 84 + 50 * 400_000 + 16
WORKER = Path(__file__).with_name("worker.py")


class SandboxUnavailable(RuntimeError):
    """This sandbox cannot run here, or it is not safe here."""


class CodeFailed(RuntimeError):
    """The AI-written code raised an error, ran too long or returned nothing useful."""


class Sandbox(ABC):
    """Runs AI-written code with no network, no secrets and no access to the computer's files."""

    name = "sandbox"

    @abstractmethod
    def command(self) -> list[str]:
        """The command that starts the locked box."""

    def environment(self) -> dict[str, str]:
        """Environment of the starter itself. Empty, because /proc/1/environ is readable in the box."""
        return {}

    def stop(self) -> None:
        """Extra clean-up after a timeout."""

    def run(self, code: str, seconds: float = 60) -> bytes:
        """Returns raw STL bytes. The caller must still treat them as hostile."""
        try:
            process = subprocess.Popen(  # noqa: S603
                self.command(),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=self.environment(),
                start_new_session=True,
                close_fds=True,
            )
        except OSError as error:
            raise SandboxUnavailable(f"{self.name} could not start: {error}") from error
        assert process.stdin and process.stdout
        late = threading.Event()

        def kill() -> None:
            late.set()
            try:  # Disconnect first: a box that is still sending data cannot be stopped.
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.stop()

        timer = threading.Timer(seconds, kill)
        timer.start()
        try:
            try:
                process.stdin.write(code.encode())
                process.stdin.close()
            except BrokenPipeError:
                pass
            answer = process.stdout.read(MAX_ANSWER + 1)
            if len(answer) > MAX_ANSWER:
                kill()
                raise CodeFailed("the model is too detailed (too many triangles)")
            process.wait()
        finally:
            timer.cancel()
            if process.poll() is None:
                kill()
                process.wait()
        if late.is_set():
            raise CodeFailed(f"the code took longer than {seconds:g} seconds and was stopped")
        if answer.startswith(b"OK\n"):
            return answer[3:]
        if answer.startswith(b"ERR\n"):
            raise CodeFailed(answer[4:].decode("utf-8", "replace"))
        raise CodeFailed("the code was stopped, probably for using too much memory or processor time")
