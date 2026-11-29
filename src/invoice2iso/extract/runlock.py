"""One recording run at a time: a lock file holding the PID of the process that made it.

Two runs at once would mean two `claude -p` calls in parallel, which this project does not do (memory,
and a clean per-call duration). A lock left by a dead process is taken over; one held by a live process
refuses the new run.
"""

from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

LOCK = Path(__file__).resolve().parents[3] / "out" / "record.lock"


class AlreadyRunning(RuntimeError):
    pass


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@contextmanager
def recording_lock(path: Path = LOCK):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            holder = int(path.read_text(encoding="utf-8").strip())
        except ValueError:
            holder = 0
        if pid_alive(holder) and holder != os.getpid():
            raise AlreadyRunning(f"another recording run holds {path} (pid {holder})")
    path.write_text(str(os.getpid()), encoding="utf-8")
    try:
        yield
    finally:
        path.unlink(missing_ok=True)
