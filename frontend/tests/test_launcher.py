"""Real managed backend ownership, collision and setup error checks."""
from pathlib import Path
import subprocess
import sys
import pytest
from aerotest.launcher import local_backend
from test_communication import BACKEND, PROFILE, Peer


def test_windows_launcher_reports_missing_virtual_environment(tmp_path):
    original = Path(__file__).resolve().parents[2] / "Start-AeroTest.cmd"
    copied = tmp_path / original.name
    copied.write_bytes(original.read_bytes())
    result = subprocess.run(["cmd.exe", "/d", "/c", str(copied)], input="\n", text=True,
                            capture_output=True, timeout=5)
    assert result.returncode == 1
    assert "Python environment is missing" in result.stdout


def test_launcher_real_desktop_startup_and_cleanup():
    result = subprocess.run([sys.executable, "-m", "aerotest.launcher", "--backend", str(BACKEND),
                             "--port", "0", "--smoke-test"], capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "event=gui_smoke_completed window_visible=True" in result.stderr


def test_missing_executable_and_profile(tmp_path):
    with pytest.raises(RuntimeError, match="executable missing"):
        with local_backend(tmp_path / "missing.exe", PROFILE, 0, 1000):
            pytest.fail("must not launch")
    with pytest.raises(RuntimeError, match="profile missing"):
        with local_backend(BACKEND, tmp_path / "missing.json", 0, 1000):
            pytest.fail("must not launch")


def test_managed_start_duration_completion_collision_and_graceful_shutdown():
    with local_backend(BACKEND, PROFILE, 0, 150) as (port, process):
        with pytest.raises(RuntimeError, match="port may already be in use"):
            with local_backend(BACKEND, PROFILE, port, 150):
                pytest.fail("duplicate backend must not start")
        assert process.poll() is None  # Collision did not touch the original owner.
        peer = Peer(port)
        try:
            catalog = peer.hello()
            assert catalog["payload"]["acquisition_duration_ns"] == 150000000
            peer.command("start")
            completed = peer.until(lambda m: m["type"] == "status" and m["payload"].get("stream_drained"))
            assert completed["payload"]["state"] == "completed"
            assert len(peer.samples) > 0
        finally:
            peer.close()
    assert process.returncode == 0
    # Same port becomes available immediately after graceful ownership cleanup.
    with local_backend(BACKEND, PROFILE, port, 1000) as (_, second):
        assert second.poll() is None
    assert second.returncode == 0


def test_managed_close_while_running_stops_backend_cleanly():
    with local_backend(BACKEND, PROFILE, 0, 300000) as (port, process):
        peer = Peer(port)
        peer.hello()
        peer.command("start")
    try:
        assert process.returncode == 0
    finally:
        peer.close()
