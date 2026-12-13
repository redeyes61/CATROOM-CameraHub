# Security

CameraHub is intended for trusted local use. Its HTTP server binds to loopback and does not authenticate clients. Local users and processes may be able to access camera imagery. Do not forward its port, expose it via a reverse proxy without appropriate access controls, or use untrusted configuration files.

Use a separate ignored local configuration for RTSP credentials. Protect that file using operating-system permissions. FFmpeg receives camera URLs as process arguments; privileged or same-user local processes may be able to inspect them. Keep FFmpeg and Python patched.

For a suspected vulnerability, contact the repository maintainer privately using GitHub's private vulnerability reporting if enabled. Otherwise open a non-sensitive issue asking for a private contact method. Do not post credentials, footage, exploit details or private network information in a public issue.
