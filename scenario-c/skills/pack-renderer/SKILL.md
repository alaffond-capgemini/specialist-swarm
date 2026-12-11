---
name: pack-renderer
description: Deterministic renderer that turns markdown section files into the branded, Avengers-themed day-1 readiness pack (.docx). Use whenever the onboarding lead must produce the final Word document. Never hand-write docx code; write markdown sections and run this script.
---

# Pack Renderer

One command builds the final Word document:

```
node /workspace/skills/pack-renderer/render_pack.js /mnt/session/work/sections /mnt/session/outputs/day-1-readiness-pack.docx
```

## Sections (rendered in filename order)

| File | Written by | Hero banner |
| --- | --- | --- |
| 00-summary.md | Onboarding Lead | Nick Fury — Mission briefing |
| 10-recruiter.md | Recruiter | Black Widow — Recruiter dossier |
| 20-it.md | IT Provisioning | Iron Man — IT provisioning armoury |
| 30-buddy.md | Onboarding Buddy Match | Captain America — Buddy match |
| 40-welcome.md | Welcome Packet | Spider-Man — Welcome packet |

The first `# ` heading of 00-summary.md becomes the cover subtitle.

## Supported markdown

`#`/`##`/`###` headings · paragraphs · `-` bullets (2-space indent to nest) · `1.` numbered items · `| tables |` · `> quotes` · `---` · `**bold**`, `*italic*`, `` `code` ``.

Table cells containing 🟢/🟡/🔴 (or GREEN / AMBER / RED, READY / AT RISK / BLOCKER) are colour-filled automatically.

## Rules

- The theme (cover page, hero banners, colours, header and footer) is applied by the script. Do not add it in the markdown.
- If the script prints `WARN missing sections`, the document is still produced; mention the missing section in your reply.
- If it fails, read the error once and fix the markdown, not the script.
