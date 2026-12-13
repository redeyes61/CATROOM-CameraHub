# CATROOM CameraHub

A local video-only camera aggregation service for streaming and automation. It shares one FFmpeg receiver per unique RTSP URL, provides MJPEG streams and snapshots, uses a bounded frame queue, and can suspend unused receivers.

## Quick start

Requires Python 3.10+ and FFmpeg on PATH. Start with the synthetic example (no cameras or credentials required):

    python camera_hub.py --config cameras.example.json --port 8871

Open http://127.0.0.1:8871/ for the preview, /health for receiver status, /live/demo for MJPEG, or /frame/demo for a JPEG snapshot.

For real cameras, create a separate ignored cameras.local.json with your RTSP URLs, dimensions, FPS and optional idle_seconds. Do not commit it. Set idle_seconds to 0 for always-ready sources. Duplicate URLs share one receiver and must use matching width, height, FPS and idle settings. The service binds only to loopback and has no authentication; do not expose it to untrusted networks.

This is an isolated source export, not a full CATROOM2077 deployment. No production settings, credentials, footage, databases, recordings, or logs are included. The repository contains only the standalone camera engine. See LICENSE for reuse terms.

## Tests

Run `python -m unittest -v test_camera_hub` with FFmpeg on PATH. The test starts a synthetic receiver on a temporary loopback port, checks idle shutdown and JPEG retrieval, and never contacts a physical camera. Set the FFMPEG environment variable to override the executable.

## OBS integration

Use a Browser Source pointing to `http://127.0.0.1:8871/view/demo`, or a Media Source using `/live/demo` with the full localhost URL. Match the output size to your scene. This project does not modify OBS settings automatically.

## Health and troubleshooting

Use `/health` to inspect each physical receiver's state, age, client count, restarts, and queue counters. `IDLE` is normal when an on-demand camera has no clients. A snapshot returns HTTP 503 if a fresh frame is not ready; retry with bounded backoff instead of displaying an old image. For OBS switches, prewarm the selected camera using `/frame/<id>` before switching the visible source.

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Test results are published in the repository's Actions tab.

## Limitations

Idle receivers need time to reconnect; prewarming with the snapshot endpoint can reduce visible switching delays. This initial release has been tested on Windows with synthetic video. Other operating systems and camera models have not been comprehensively validated.

## Reproducible benchmark

Run `python benchmark_camera_hub.py --trials 3` to measure cold and warm snapshot latency, shared decoding, and idle shutdown with synthetic video. See [benchmark method and initial results](docs/benchmark.md). The initial Windows test verified decoder sharing and idle shutdown across three trials. These results do not represent real-camera or OBS end-to-end performance.
