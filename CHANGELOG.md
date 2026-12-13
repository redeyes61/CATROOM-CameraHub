# Changelog

## Unreleased

- Validate camera configuration before launching FFmpeg and reject inconsistent shared-camera settings.
- Return HTTP 503 instead of a stale snapshot when the receiver stops producing frames.
- Enforce the JPEG size ceiling even when the end marker arrives in the same read.
- Add regression coverage for invalid settings, duplicate IDs, shared aliases and stale images.


## Initial public source release ? 2026-12-13

- Video-only FFmpeg receiver sharing for duplicate camera URLs.
- Loopback MJPEG streams, snapshots, preview pages and receiver health.
- Bounded receiver queue and output pacing.
- Optional idle shutdown and on-demand wakeup.
- Credential-free synthetic configuration and integration smoke test.
- MIT licensing, contribution guidance and local-use security documentation.

This is the first public source release, extracted from a live streaming system. External adoption and cross-platform compatibility have not yet been established.
