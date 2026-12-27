"""Own one local backend process, then reuse the existing desktop entry point."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]


@contextmanager
def local_backend(executable: Path, profile: Path, port: int, duration_ms: int):
    if not executable.is_file():
        raise RuntimeError(f"Backend executable missing: {executable}. Build C++ once using the README instructions.")
    if not profile.is_file():
        raise RuntimeError(f"Synthetic profile missing: {profile}")
    process = subprocess.Popen([str(executable), "--serve", str(profile), "--port", str(port),
                                "--duration-ms", str(duration_ms), "--managed-stdin", "1"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    output = queue.Queue(maxsize=1)
    def read_startup():
        output.put(process.stdout.readline())
    reader = threading.Thread(target=read_startup, daemon=True)
    reader.start()
    try:
        try:
            line = output.get(timeout=8)
        except queue.Empty as error:
            raise RuntimeError("Backend startup timed out; check the executable and port.") from error
        match = re.fullmatch(r"Listening on 127\.0\.0\.1:(\d+) \(synthetic telemetry v1\)\s*", line)
        if not match:
            raise RuntimeError(f"Backend did not start: {line.strip() or 'process exited'}. "
                               "The port may already be in use. Close the other launcher or choose --port 0; "
                               "use the standalone GUI to connect to an existing backend.")
        yield int(match[1]), process
    finally:
        process.stdin.close()  # Server sees EOF and stops its DAQ/transport through RAII.
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            print("Backend shutdown timed out; terminating the owned process.", file=sys.stderr)
            process.terminate()
            process.wait(timeout=5)
        reader.join(timeout=1)
        process.stdout.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Start the existing local synthetic backend and dashboard; no rebuild.")
    parser.add_argument("--port", type=int, default=45454, help="0 chooses a free port; default 45454.")
    parser.add_argument("--duration-ms", type=int, default=300000)
    parser.add_argument("--backend", type=Path)
    parser.add_argument("--smoke-test", action="store_true")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535 or not 1 <= args.duration_ms <= 86400000:
        parser.error("port must be 0..65535 and duration must be 1..86400000 ms")
    executable = args.backend
    if executable is None:
        candidates = [ROOT / f"build/windows-msvc/backend/{config}/aerotest_backend.exe" for config in ("Debug", "Release")]
        available = [path for path in candidates if path.is_file()]
        executable = max(available, key=lambda path: path.stat().st_mtime_ns) if available else candidates[0]
    try:
        with local_backend(executable, ROOT / "config/profiles/generic_demo.json", args.port, args.duration_ms) as (port, process):
            from aerotest.app import main as desktop
            return desktop(["--connect", "--port", str(port)] + (["--smoke-test"] if args.smoke_test else []))
    except (OSError, RuntimeError, ImportError) as error:
        print(f"AeroTest startup failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
