# Reproducible synthetic benchmark

Run this separately from your live camera server:

```sh
python benchmark_camera_hub.py --trials 3
```

The script uses FFmpeg's synthetic 320x240 test input at 8 FPS, two logical camera names mapped to one receiver, and a two-second idle timeout. It measures HTTP JPEG snapshot latency after idle shutdown and while the decoder is warm. It checks that the alias uses the same decoder and that the receiver returns to idle with no FFmpeg process.

## Initial measurement

Measured on a Windows development machine, December 13, 2026; three trials.

| Metric | Result |
| --- | --- |
| Cold snapshot latency (ms) | 422.2, 90.9, 397.6 |
| Median cold snapshot latency | 397.6 ms |
| Warm alias snapshot latency (ms) | 0.9, 1.0, 1.4 |
| Median warm alias snapshot latency | 1.0 ms |
| Shared decoder | Verified in all trials |
| Idle decoder shutdown | Verified in all trials |

These are small synthetic-input measurements, not RTSP performance or end-to-end OBS latency. They do not quantify CPU or GPU savings. Real cameras, resolutions, network conditions and hardware can yield very different results.

To compare results, report the OS, Python/FFmpeg versions, input resolution and FPS, trial count, and aggregate timings. Do not include camera URLs, private addresses, machine names, process IDs, or images.
