---
name: ask-before-push-target
description: Never pick or create a git remote/repo on my own — ask which repo to push to first
metadata:
  node_type: memory
  type: feedback
  originSessionId: 6eee1558-e5d8-4983-8e48-db0a115920a3
  modified: 2026-12-13T13:57:57.093Z
---

"จะ push ขึ้น git" only means the user intends to push; it does not authorize choosing the destination. On 2026-12-13 I created two private GitHub repos (tukkie-firmware, tukkie-project) and pushed without asking which repo to use; the user objected: "ยังไม่ได้สั่งเลยว่า จะใช้ repo ไหน".

**Why:** where code goes (account, repo name, one repo or two, new or existing) is the user's decision, and creating repos is outward-facing.

User repeated firmly afterwards: "อย่าทำอะไรแบบนี้อีก". The user is also in a GitHub organization (Yellow-Idea), so where a repo lives matters to them.

**How to apply:** before any push to a new remote or `gh repo create`, ask which repo/URL to use and wait for the answer; propose a name only as a suggestion. Local prep (commits, config files) is fine.
