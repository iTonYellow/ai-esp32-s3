---
name: minimize-ram-cpu
description: Every น้องตุ๊กกี้ firmware feature must be designed to use as little RAM and CPU as possible on the ESP32-S3
metadata:
  node_type: memory
  type: feedback
  originSessionId: 22e53ed2-3236-4508-b32d-288c722fd388
  modified: 2026-12-11T00:05:32.147Z
---

When designing or implementing any feature of the น้องตุ๊กกี้ firmware, keep its RAM use (internal SRAM especially, then PSRAM) and CPU load as low as possible. State the expected cost when proposing a feature.

**Why:** the user said so explicitly on 2026-12-11. The ESP32-S3 already carries ESP-SR, Wi-Fi, TLS and LVGL with software 90° rotation, and only about 180 KB of internal RAM is left after the display is set up.

**How to apply:**
- Prefer the leaner option, e.g. disable unused xiaozhi features (OTA, MQTT, MCP) and put large buffers in PSRAM.
- Redraw only the dirty areas of the screen.
- Avoid polling loops.
- When a choice trades resources for convenience, call out the cost.
- Verify on the board with heap_caps / CPU usage logs rather than guessing.

See [[tukkie-ui-canvas]].
