"""Live seek accuracy test (AC-05): launch REAL mpv with --start=T, measure time-pos via IPC.

Proof that "click timestamp -> open + seek" lands within tolerance of the target.
Usage:
    .venv\\Scripts\\python scripts\\live_seek_test.py [video_path] [t1,t2,...]
Exit codes: 0 = all targets within tolerance; 1 = out of tolerance; 2 = setup problem.
"""
from __future__ import annotations

import contextlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.player.mpv_adapter import find_player  # noqa: E402

TOLERANCE_SECONDS = 2.0
IPC_TIMEOUT_SECONDS = 25.0


def _read_json_until(request_id: int, fh, deadline: float):
    """Read newline-delimited JSON from the pipe until our request_id answer arrives."""
    while time.monotonic() < deadline:
        line = fh.readline()
        if not line:
            if time.monotonic() >= deadline:
                return None
            continue
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line.decode("utf-8", "replace"))
        except json.JSONDecodeError:
            continue
        if isinstance(msg, dict) and msg.get("request_id") == request_id:
            return msg
    return None


def measure_one(exe: str, video: Path, target: float) -> dict:
    """Launch mpv at --start=target, ask IPC for time-pos, return measurements."""
    pipe = rf"\\.\pipe\mpv-live-seek-{int(time.time() * 1000) % 1000000}-{int(target * 1000)}"
    cmd = [
        exe,
        "--no-config",
        "--force-window=yes",
        f"--start={target:.3f}",
        "--idle=yes",
        "--mute=yes",
        f"--input-ipc-server={pipe}",
        str(video),
    ]
    t0 = time.monotonic()
    proc = subprocess.Popen(cmd, shell=False, close_fds=True)
    result: dict = {"target": target, "proc": proc}
    fh = None
    try:
        # mpv creates the pipe server asynchronously; retry connect briefly.
        # Buffered r+b handle: readline() for responses + write() for commands.
        deadline_connect = time.monotonic() + IPC_TIMEOUT_SECONDS
        while time.monotonic() < deadline_connect:
            try:
                fh = open(pipe, "r+b")  # noqa: SIM115 — handle lives until finally
                break
            except (OSError, FileNotFoundError):
                if proc.poll() is not None:
                    raise RuntimeError(
                        f"mpv exited early (rc={proc.returncode})") from None
                time.sleep(0.15)
        if fh is None:
            raise RuntimeError("mpv IPC pipe never appeared")

        rid = 1
        fh.write(json.dumps({"command": ["get_property", "time-pos"],
                             "request_id": rid}).encode() + b"\n")
        rid += 1
        fh.write(json.dumps({"command": ["get_property", "duration"],
                             "request_id": rid}).encode() + b"\n")
        fh.flush()
        deadline = time.monotonic() + IPC_TIMEOUT_SECONDS
        pos_msg = _read_json_until(1, fh, deadline)
        dur_msg = _read_json_until(2, fh, time.monotonic() + IPC_TIMEOUT_SECONDS)
        elapsed = time.monotonic() - t0

        if not pos_msg or pos_msg.get("error") != "success":
            raise RuntimeError(f"IPC time-pos failed: {pos_msg}")
        pos = float(pos_msg.get("data"))
        dur = None
        if dur_msg and dur_msg.get("error") == "success":
            dur = float(dur_msg.get("data") or 0.0)
        result.update({
            "pos": pos,
            "delta": abs(pos - target),
            "duration": dur,
            "wall_seconds": elapsed,
        })
    finally:
        if fh is not None:
            with contextlib.suppress(Exception):
                fh.close()
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    return result


def main(argv: list[str]) -> int:
    video = Path(argv[1]) if len(argv) > 1 else ROOT / "tests" / "fixtures" / "sample_thai_speech.mp4"
    targets = [10.0, 25.5, 45.25]
    if len(argv) > 2:
        targets = [float(x) for x in argv[2].split(",")]
    if not video.exists():
        print(f"FAIL: not found video: {video}", file=sys.stderr)
        return 2

    kind, exe = find_player("")
    if kind != "mpv":
        print(f"FAIL: this test measures mpv IPC seek; found {kind} at {exe}", file=sys.stderr)
        return 2

    print(f"player: {kind} -> {exe}")
    print(f"video:  {video}")
    print(f"tolerance: {TOLERANCE_SECONDS:.1f}s (AC-05)\n")

    ok = True
    for t in targets:
        try:
            r = measure_one(exe, video, t)
        except RuntimeError as e:
            print(f"target {t:>7.2f}s : ERROR {e}")
            ok = False
            continue
        mark = "OK " if r["delta"] <= TOLERANCE_SECONDS else "OUT"
        if r["delta"] > TOLERANCE_SECONDS:
            ok = False
        dur = f", duration={r['duration']:.1f}s" if r.get("duration") else ""
        print(f"[{mark}] target {t:>7.2f}s -> time-pos {r['pos']:>7.2f}s "
              f"(delta {r['delta']:.2f}s, open+seek wall {r['wall_seconds']:.1f}s{dur})")

    print("\nRESULT:", "PASS (all within tolerance)" if ok else "FAIL (out of tolerance)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
