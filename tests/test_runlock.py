import os
import subprocess
import sys

import pytest

from invoice2iso.extract.runlock import AlreadyRunning, pid_alive, recording_lock


def test_a_live_pid_is_alive_and_a_finished_one_is_not():
    assert pid_alive(os.getpid())
    done = subprocess.Popen([sys.executable, "-c", "pass"])
    done.wait()
    assert not pid_alive(done.pid)
    assert not pid_alive(0)


def test_the_lock_is_held_during_a_run_and_removed_after(tmp_path):
    path = tmp_path / "record.lock"
    with recording_lock(path):
        assert path.read_text() == str(os.getpid())
    assert not path.exists()


def test_a_lock_held_by_a_live_process_refuses_a_second_run(tmp_path):
    path = tmp_path / "record.lock"
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        path.write_text(str(other.pid))
        with pytest.raises(AlreadyRunning, match=str(other.pid)), recording_lock(path):
            pass
        assert path.read_text() == str(other.pid)  # left alone
    finally:
        other.kill()
        other.wait()


def test_a_lock_left_by_a_dead_process_is_taken_over(tmp_path):
    path = tmp_path / "record.lock"
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    path.write_text(str(gone.pid))
    with recording_lock(path):
        assert path.read_text() == str(os.getpid())
