# Roadmap

CameraHub is a small, newly published project extracted from a continuously operated livestream. Its goal is to reduce duplicated camera decoding and make local camera feeds easier to use from OBS and automation software.

## Near-term work

- Validate Windows and Linux setup instructions against clean installations.
- Measure idle CPU savings and cold-start latency with a reproducible synthetic benchmark.
- Improve reconnect and client-disconnect regression coverage.
- Add a safe method for reporting camera compatibility without sharing credentials or footage.
- Review localhost browser access and document secure deployments.

## How to help

Try the synthetic example first, then test a camera on your own machine. Report the operating system, Python and FFmpeg versions, symptoms, and redacted diagnostic counters. Real compatibility reports and actionable bug reports are more valuable than popularity metrics.

No external adoption or performance guarantees are claimed. See CONTRIBUTING.md and SECURITY.md.
