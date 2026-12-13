"""Synthetic integration smoke test. Never opens a real camera."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.request import urlopen
import socket

ROOT = Path(__file__).resolve().parent

class CameraHubSmoke(unittest.TestCase):
    def test_synthetic_receiver(self):
        ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with tempfile.TemporaryDirectory() as td:
            config = Path(td) / "demo.json"
            config.write_text(json.dumps({"ffmpeg": ffmpeg, "cameras": [
                {"id": "demo", "mode": "synthetic", "width": 320,
                 "height": 240, "fps": 8, "idle_seconds": 3}
            ]}), encoding="utf-8")
            proc = subprocess.Popen(
                [sys.executable, str(ROOT / "camera_hub.py"), "--config",
                 str(config), "--port", str(port)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            base = f"http://127.0.0.1:{port}"
            def health():
                with urlopen(base + "/health", timeout=2) as response:
                    return json.load(response)["receivers"][0]
            def wait_for(check, timeout=15):
                end = time.monotonic() + timeout
                while time.monotonic() < end:
                    try:
                        if check():
                            return
                    except OSError:
                        pass
                    time.sleep(.15)
                self.fail("Timed out waiting for receiver")
            try:
                wait_for(lambda: health()["state"] == "IDLE")
                with urlopen(base + "/frame/demo", timeout=8) as response:
                    jpeg = response.read()
                    self.assertEqual(response.headers.get_content_type(), "image/jpeg")
                    self.assertTrue(jpeg.startswith(b"\xff\xd8"))
                    self.assertTrue(jpeg.endswith(b"\xff\xd9"))
                wait_for(lambda: health()["state"] == "IDLE")
            finally:
                # Allow normal idle cleanup before stopping the HTTP process.
                try:
                    wait_for(lambda: health()["decoder_pid"] is None, timeout=8)
                finally:
                    proc.terminate()
                    proc.wait(timeout=10)

if __name__ == "__main__":
    unittest.main()

