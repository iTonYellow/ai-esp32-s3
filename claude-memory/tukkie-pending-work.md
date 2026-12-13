---
name: tukkie-pending-work
description: What is left on น้องตุ๊กกี้ as of 2026-12-12 and the decisions still open — read when resuming
metadata:
  node_type: memory
  type: project
  originSessionId: 22e53ed2-3236-4508-b32d-288c722fd388
  modified: 2026-12-13T09:21:19.834Z
---

State on 2026-12-12: firmware branch `tukkie`, everything committed (last: 15d4e3a OTA over Wi-Fi). Not pushed anywhere (2026-12-13: I created two GitHub repos without asking; user deleted them and removed nothing else — origin remotes removed; user will name the repo later, see [[ask-before-push-target]]). Local: firmware commit dd9e6ea adds sdkconfig.defaults.tukkie; project root is a local git repo (README, .gitignore, claude-memory/). Fresh clone builds with `sdkconfig.defaults.tukkie` (verified identical sdkconfig + build OK).

Waiting on the board (user must plug in USB):
1. Flash 1.0.0 by USB (last cable flash), then end-to-end OTA test: release a test 1.0.1 with `tukkie_tools/release.py` (uploads to the public bucket — ask first), watch notice → install → reboot → Settings shows 1.0.1; watch internal RAM during download.
2. First hardware test of the calendar, voice reminders, reminder ring/snooze, moon + lunar day (calendar and home), "วันนี้ขึ้นกี่ค่ำ".

Proposed, not started (user paused 2026-12-12 with "เบื้องต้นพอแค่นี้ก่อน"):
- Reminder ring speaks via Gemini (open a session, send a clientContent text; chime fallback when offline/busy). Open questions: voice replies "รับทราบ"/"เลื่อน 10 นาที"? alarms speak too? Make the canvas flow first, as usual.
- Precompute วันพระ/ค่ำ/holiday tables to 2580 in gen_thaidays.py (option 1); cabinet special holidays still need yearly updates.
- Known limits: alarm + reminder in the same minute → only the first rings; no voice "อัปเดตเครื่อง".
- Optional: CJK fonts, more settings, Claude quota widget [[claude-quota-widget-deferred]], morning briefing.

Added 2026-12-13 (canvas only, no firmware yet):
- โหมดจับฉลาก designed on canvas (AppDraw artboard): set N (2–99, +/−, or voice "ตุ๊กกี้ จับฉลาก 7 คน"), tap to draw 1..N without repeats, numbers flip and slow down to the result, side list of drawn numbers, works offline (only voice needs net). No special rules, no names, no history across rounds. Firmware plan: Fisher–Yates once with esp_random into uint8_t[N].
- Home got a page 2 (‹ › pager replaced the dashed hint box); weather/pm/lotto/stock moved to the end of ICONS. Open: keep 12 on page 1 (stock alone on page 2) or move all four to page 2 — user hasn't answered.
- Gemini web search (googleSearch tool, e.g. tide times at เกาะรอก) explained; user said not now. Translate mode should stay without tools.

**Why:** the user wants to resume exactly where this stopped in a later session.
**How to apply:** when they ask what is left or say to continue, start from this list (verify against `git log` first) and ask which item; keep the workflow: canvas preview → firmware → build/tests → ask before commit. See [[tukkie-ota-r2]], [[tukkie-ui-canvas]].
