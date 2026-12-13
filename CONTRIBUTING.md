# Contributing

Contributions to CameraHub are welcome. Use GitHub issues to describe a reproducible problem or proposed improvement, then submit a focused pull request.

## Local development

Install Python 3.10+ and FFmpeg. Run:

```sh
python -m unittest -v test_camera_hub
```

The smoke test uses synthetic video on a temporary loopback port and does not require cameras or OBS. Use the demo configuration when developing or reporting issues. Keep changes small, explain tradeoffs, and add tests for behavior changes.

## Privacy and security

Never commit real camera URLs, credentials, tokens, room footage, production configurations, or viewer records. Redact logs before including them in issues. Do not expose the unauthenticated HTTP interface to a network. For vulnerabilities, follow SECURITY.md.

Contributed code is distributed under the repository's MIT license.
