"""The only program that runs inside the sandbox. It runs AI-written CAD code and returns an STL.

Input: Python code on standard input. Output: b"OK\n" and STL bytes, or b"ERR\n" and a message.
It must not import anything from the rest of the project, because the sandbox cannot see it.
"""

import os
import sys
import traceback

LIMITS = {"cpu_seconds": 50, "memory": 6 * 1024**3, "file": 64 * 1024**2, "processes": 128, "open_files": 256}


def lower_limits() -> None:
    import resource as r

    for kind, value in (
        (r.RLIMIT_CPU, LIMITS["cpu_seconds"]),
        (r.RLIMIT_AS, LIMITS["memory"]),
        (r.RLIMIT_FSIZE, LIMITS["file"]),
        (r.RLIMIT_NPROC, LIMITS["processes"]),
        (r.RLIMIT_NOFILE, LIMITS["open_files"]),
        (r.RLIMIT_CORE, 0),
    ):
        hard = r.getrlimit(kind)[1]
        limit = value if hard == r.RLIM_INFINITY else min(value, hard)
        r.setrlimit(kind, (limit, limit))


def block_system_calls() -> None:
    """Tells the Linux kernel to refuse new processes, new programs, sockets, tracing and mounts.

    Threads stay allowed, because the CAD library needs them. This cannot be undone from inside.
    """
    import ctypes
    import platform
    import struct

    numbers = {
        "x86_64": (0xC000003E, 56, [57, 58, 59, 322, 41, 53, 101, 165, 272, 308, 321, 425, 310, 311]),
        "aarch64": (0xC00000B7, 220, [221, 281, 198, 199, 117, 40, 97, 268, 280, 425, 270, 271]),
    }
    if platform.machine() not in numbers:
        raise OSError(f"no system-call filter for {platform.machine()}")
    arch, clone, refused = numbers[platform.machine()]
    allow, deny, missing = 0x7FFF0000, 0x00050000 | 1, 0x00050000 | 38
    load, equal, greater, test, give = 0x20, 0x15, 0x35, 0x45, 0x06

    steps = [(load, 0, 0, 4), (equal, 1, 0, arch), (give, 0, 0, deny), (load, 0, 0, 0)]
    steps += [(greater, 0, 1, 0x40000000), (give, 0, 0, deny)]
    steps += [(equal, 0, 1, 435), (give, 0, 0, missing)]  # clone3: the C library then uses clone
    for number in refused:
        steps += [(equal, 0, 1, number), (give, 0, 0, deny)]
    steps += [(equal, 0, 3, clone), (load, 0, 0, 16), (test, 1, 0, 0x00010000), (give, 0, 0, deny)]
    steps += [(give, 0, 0, allow)]
    code = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *step) for step in steps))
    program = ctypes.create_string_buffer(struct.pack("HxxxxxxP", len(steps), ctypes.addressof(code)))
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, ctypes.byref(program), 0, 0):
        raise OSError(ctypes.get_errno(), "the system-call filter could not be started")


def to_stl(result) -> bytes:
    from build123d import Compound, Part, export_stl

    if hasattr(result, "part"):
        result = result.part
    if isinstance(result, (list, tuple)):
        joined = Part()
        for piece in result:
            joined += piece
        result = joined
    if not hasattr(result, "volume") or result.volume <= 0:
        raise ValueError("`result` must be a 3D solid with a volume above zero")
    if isinstance(result, list):
        result = Compound(children=result)
    path = "/job/out.stl"
    if not export_stl(result, path, tolerance=0.02, angular_tolerance=0.12):
        raise ValueError("the solid could not be exported")
    with open(path, "rb") as file:
        return file.read()


def main() -> None:
    answer = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)  # Printing from the AI code must not disturb the answer.
    code = sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        lower_limits()
        os.chdir("/job")
        space: dict = {"__name__": "__job__"}
        exec("from build123d import *\nimport math\n", space)  # noqa: S102
        block_system_calls()
        exec(compile(code, "model_code.py", "exec"), space)  # noqa: S102
        if "result" not in space:
            raise NameError("the code must store the finished solid in a variable named `result`")
        data = b"OK\n" + to_stl(space["result"])
    except BaseException as error:  # noqa: BLE001 - every failure must be reported to the agent
        lines = [f"line {f.lineno}" for f in traceback.extract_tb(error.__traceback__) if f.filename == "model_code.py"]
        where = f" at {lines[-1]}" if lines else ""
        data = f"ERR\n{type(error).__name__}{where}: {error}".encode()[:1500]
    answer.write(data)
    answer.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
