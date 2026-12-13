---
name: claude-quota-widget-deferred
description: Deferred idea (2026-12-10) — show Claude 5-hour/weekly quota bars on น้องตุ๊กกี้ via Mac background agent → Cloudflare Worker → ESP32
metadata:
  node_type: memory
  type: project
  originSessionId: 22e53ed2-3236-4508-b32d-288c722fd388
  modified: 2026-12-10T12:38:13.911Z
---

User wants, later (not now), a widget on the ESP32 home screen showing Claude subscription usage: 5-hour and weekly bars with reset times. Deferred on 2026-12-10.

Chosen direction (suggested to the user by someone else, explained and accepted): a background agent on the Mac reads the quota, then syncs it to a Cloudflare Worker that holds the latest value. The board polls the Worker. The OAuth token stays on the Mac only, and the Worker needs a shared secret.

**Why:** with the Worker the board can read the value from any network, and the Worker keeps the last value while the Mac is off.

**How to apply:** when the user resumes this, first check how Claude Code exposes quota data (status line JSON, /usage, etc.). This is still unverified. The empty 12th slot on Home (see [[tukkie-ui-canvas]]) is the natural spot for it.
