"""Measure synthetic CameraHub cold wake, warm snapshots, and shared receivers.

No credentials or physical camera inputs. Run in a separate process:
    python benchmark_camera_hub.py --trials 3
"""
import argparse
import json
import statistics
import threading
import time
from urllib.request import urlopen

from camera_hub import Receiver, server, STOP


def benchmark(ffmpeg, trials):
    camera = dict(id="demo", mode="synthetic", width=320, height=240,
                  fps=8, idle_seconds=2)
    receiver = Receiver(camera, ffmpeg)
    srv = server({"demo": receiver}, {"demo": "demo", "alias": "demo"}, 0)
    http = threading.Thread(target=srv.serve_forever, daemon=True)
    receiver.thread.start()
    receiver.clock.start()
    http.start()
    base = f"http://127.0.0.1:{srv.server_port}"

    def health():
        with urlopen(base + "/health", timeout=3) as response:
            return json.load(response)

    def idle():
        end = time.monotonic() + 15
        while time.monotonic() < end:
            row = health()["receivers"][0]
            if row["state"] == "IDLE" and row["decoder_pid"] is None:
                return
            time.sleep(.1)
        raise RuntimeError("Receiver did not become idle")

    def snapshot(key):
        start = time.perf_counter()
        with urlopen(base + "/frame/" + key, timeout=8) as response:
            body = response.read()
            if (response.headers.get_content_type() != "image/jpeg"
                    or not body.startswith(b"\xff\xd8")
                    or not body.endswith(b"\xff\xd9")):
                raise RuntimeError("Invalid JPEG")
        return round((time.perf_counter() - start) * 1000, 1)

    cold, warm = [], []
    try:
        for _ in range(trials):
            idle()
            cold.append(snapshot("demo"))
            first = health()
            warm.append(snapshot("alias"))
            second = health()
            if (len(second["receivers"]) != 1
                    or second["aliases"]["alias"] != "demo"
                    or first["receivers"][0]["decoder_pid"] is None
                    or first["receivers"][0]["decoder_pid"] != second["receivers"][0]["decoder_pid"]):
                raise RuntimeError("Alias did not share the active decoder")
            idle()
        return {
            "input": "synthetic 320x240 at 8 fps",
            "trials": trials,
            "cold_snapshot_ms": cold,
            "warm_alias_snapshot_ms": warm,
            "median_cold_ms": statistics.median(cold),
            "median_warm_ms": statistics.median(warm),
            "shared_decoder_verified": True,
            "idle_shutdown_verified": True,
        }
    finally:
        STOP.set()
        srv.shutdown()
        srv.server_close()
        receiver.kill(receiver.proc)
        receiver.thread.join(3)
        receiver.clock.join(2)
        http.join(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--trials", type=int, choices=range(1, 11), default=3)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.ffmpeg, args.trials), indent=2))

