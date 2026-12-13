---
name: tukkie-ota-r2
description: Where Tukkie OTA firmware is hosted (Cloudflare R2 bucket and public URL)
metadata:
  node_type: memory
  type: reference
  originSessionId: 22e53ed2-3236-4508-b32d-288c722fd388
  modified: 2026-12-12T09:30:26.870Z
---

OTA firmware for น้องตุ๊กกี้ is hosted in the user's Cloudflare R2 bucket `tukkie-ota`, public URL https://pub-250f0e8bf8d64a8d9e442b762e085996.r2.dev (created 2026-12-12). Upload with `npx wrangler r2 object put tukkie-ota/<name> --file <path> --remote` (wrangler is logged in on the Mac; set WRANGLER_HIDE_BANNER=true).

The bucket is public, so never upload a firmware with a secret baked in (the Gemini key must stay empty in sdkconfig; it lives in NVS). Related: [[minimize-ram-cpu]], [[claude-quota-widget-deferred]] (also planned on Cloudflare).
