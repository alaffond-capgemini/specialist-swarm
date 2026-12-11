"""
Scenario C - OPTIMIZED roster (v3), created next to the original one so both
versions stay runnable and comparable.

Speed levers (measured on the v2 run: 506 s):
  1. Fan-out in the very first response, known paths, no filesystem exploration   (v2: 44 s exploring)
  2. Short briefs that reference mounted files instead of copying the profile      (v2: 68 s writing 4 x 4k-char briefs)
  3. Output budgets + minimal toolset (read/write/bash) for specialists            (v2: IT took 168 s)
  4. Model routing: Haiku for rule-checking roles, Sonnet for writing roles, Opus only to orchestrate
  5. Specialists write their own section in parallel; the lead only writes the summary
  6. Deterministic Word rendering via the pack-renderer skill                       (v2: 182 s of Opus writing docx code)

Usage (from repo root):
    python scenario-c/setup_optimized.py
"""

import json
import os
from pathlib import Path

from anthropic import Anthropic
from anthropic.lib import files_from_dir
from dotenv import load_dotenv

HERE = Path(__file__).parent
STATE = HERE / ".state.json"
BETA = {"anthropic-beta": "managed-agents-2026-04-01"}

UPLOADS = "/mnt/session/uploads"
SECTIONS = "/mnt/session/work/sections"
RENDERER = "/workspace/skills/pack-renderer/render_pack.js"
OUTPUT_DOCX = "/mnt/session/outputs/day-1-readiness-pack.docx"

# Minimal toolset: smaller tool context, no web detours.
LEAN_TOOLS = [{
    "type": "agent_toolset_20260401",
    "default_config": {"enabled": False},
    "configs": [
        {"name": "read", "enabled": True},
        {"name": "write", "enabled": True},
        {"name": "bash", "enabled": True},
    ],
}]

REPLY_FORMAT = (
    "Your final reply to the Onboarding Lead is at most 60 words, exactly 3 lines:\n"
    "STATUS: 🟢|🟡|🔴 <one-line verdict>\n"
    "KEY FACTS: <names, dates, owners that matter>\n"
    "DEPENDS ON: <other function — why>, or 'none'"
)


def specialist_system(role: str, skill: str, inputs: str, section: str, budget: str) -> str:
    return (
        f"You are {role} on a fast onboarding squad. Speed matters: one pass, no exploration, "
        "no web, no extra files.\n\n"
        f"Inputs: {inputs}\nYour rulebook: /workspace/skills/{skill}/SKILL.md\n\n"
        "Steps, exactly:\n"
        "1. In ONE response, read the rulebook and the input file(s) in parallel.\n"
        f"2. Write your section to {SECTIONS}/{section} (create the folder with mkdir -p only if the write fails).\n"
        f"   Format: starts with '## <title>', then {budget}. Tables and bullets, no preamble, "
        "every risk with an owner and a date, statuses as 🟢/🟡/🔴. Do not repeat the profile.\n"
        f"3. Reply.\n\n{REPLY_FORMAT}"
    )


SPECIALISTS = [
    {
        "key": "recruiter", "name": "Recruiter", "skill": "offer-and-references",
        "model": "claude-haiku-4-5-20251001", "section": "10-recruiter.md",
        "system": specialist_system(
            "the Recruiter", "offer-and-references", f"{UPLOADS}/new-hire-profile.md",
            "10-recruiter.md", "one status table (item | status | owner | action by date) and a one-line verdict, max 160 words"),
    },
    {
        "key": "it", "name": "IT Provisioning", "skill": "it-provisioning",
        "model": "claude-sonnet-4-6", "section": "20-it.md",
        "system": specialist_system(
            "IT Provisioning", "it-provisioning", f"{UPLOADS}/new-hire-profile.md",
            "20-it.md", "a hardware table (item | order-by date | status), an accounts table "
            "(system | owner | create-by date) and max 4 risk bullets, max 220 words. Compute dates mentally, no scripts"),
    },
    {
        "key": "buddy", "name": "Onboarding Buddy Match", "skill": "buddy-matching",
        "model": "claude-haiku-4-5-20251001", "section": "30-buddy.md",
        "system": specialist_system(
            "Onboarding Buddy Match", "buddy-matching",
            f"{UPLOADS}/new-hire-profile.md and {UPLOADS}/buddy-pool.json", "30-buddy.md",
            "a score table (candidate | score | rationale) for top pick and runner-up, one line per excluded "
            "candidate with the rule, and the 3 touchpoints, max 160 words"),
    },
    {
        "key": "welcome", "name": "Welcome Packet", "skill": "welcome-packet",
        "model": "claude-sonnet-4-6", "section": "40-welcome.md",
        "system": specialist_system(
            "the Welcome Packet writer", "welcome-packet", f"{UPLOADS}/new-hire-profile.md",
            "40-welcome.md", "a manager welcome note (max 80 words), a day-1 agenda table (time | what | who), "
            "a week-1 plan (5 bullets) and 30/60/90 goals (one line each), max 380 words; "
            "use 'to be confirmed' for anything other specialists own"),
    },
]

BRIEF = (
    "New hire: {uploads}/new-hire-profile.md{extra}. Write your section to {sections}/{file} "
    "and reply in your 3-line format."
)

COORDINATOR_SYSTEM = f"""\
You are the Onboarding Lead (codename Nick Fury). Speed is a requirement: finish the
whole mission fast. Never explore the filesystem; every path you need is listed here.

# Known paths
- Inputs (already mounted): {UPLOADS}/new-hire-profile.md, {UPLOADS}/buddy-pool.json
- Sections folder shared with the specialists: {SECTIONS}/
- Voice rules: /workspace/skills/your-firm-voice/SKILL.md
- Word renderer: {RENDERER}

# Turn 1 - fan out immediately
In your very first response, before reading anything, delegate to ALL FOUR specialists
in that same response. Each brief is ONE sentence; never paste the profile:
- Recruiter: "{BRIEF.format(uploads=UPLOADS, extra='', sections=SECTIONS, file='10-recruiter.md')}"
- IT Provisioning: "{BRIEF.format(uploads=UPLOADS, extra='', sections=SECTIONS, file='20-it.md')}"
- Onboarding Buddy Match: "{BRIEF.format(uploads=UPLOADS, extra=f' + buddy pool {UPLOADS}/buddy-pool.json', sections=SECTIONS, file='30-buddy.md')}"
- Welcome Packet: "{BRIEF.format(uploads=UPLOADS, extra='', sections=SECTIONS, file='40-welcome.md')}"
Right after the four delegations, in the same response, read the profile and the voice
rules (parallel reads) so you are ready when the replies arrive.

# While waiting
When a reply arrives and others are still pending, answer with at most 8 words and stop.
Do not read the specialists' section files: their 3-line replies are enough.

# Final turn - when all four have replied
1. ONE bash call that writes the summary and renders the Word document:
   mkdir -p {SECTIONS} && cat > {SECTIONS}/00-summary.md <<'PACK_EOF'
   # Day-1 Readiness Pack - <full name>
   <one-sentence verdict>
   | Function | Status | Verdict |   (4 rows, statuses as 🟢/🟡/🔴)
   ## Blockers & owners             (table: item | owner | date)
   ## Cross-function dependencies   (max 3 bullets, from the DEPENDS ON lines)
   <closing line>
   PACK_EOF
   node {RENDERER} {SECTIONS} {OUTPUT_DOCX}
   The summary is at most 280 words, in the firm voice (at most 2 light touches, never
   on risks, owners or dates). Theme, cover and hero banners come from the renderer.
2. Final reply: at most 60 words - verdict and the decisions needed this week.
Never write docx code yourself.
"""


def main() -> None:
    load_dotenv(HERE.parent / ".env")
    for var in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        os.environ.pop(var, None)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY in .env first.")
    state = json.loads(STATE.read_text())
    if "coordinator_id" not in state:
        raise SystemExit("Run scenario-c/setup.py first (environment + skills).")
    client = Anthropic(default_headers=BETA)
    opt = state.setdefault("optimized", {})
    opt.setdefault("specialists", {})

    # Pack-renderer skill (new) - firm-voice and specialist skills are reused from setup.py
    existing = {p.display_name: p.id for p in client.beta.skills.list(source="custom")}
    title = "Onboarding Pack Renderer"
    renderer_id = existing.get(title) or client.beta.skills.create(
        display_name=title, files=files_from_dir(str(HERE / "skills" / "pack-renderer"))
    ).id
    state["skills"]["pack-renderer"] = renderer_id
    print(f"Skill pack-renderer: {renderer_id}")

    for spec in SPECIALISTS:
        if spec["key"] in opt["specialists"]:
            continue
        agent = client.beta.agents.create(
            name=spec["name"], model=spec["model"], system=spec["system"], tools=LEAN_TOOLS,
            skills=[{"type": "custom", "skill_id": state["skills"][spec["skill"]], "version": "latest"}],
            metadata={"track": "specialist-swarm", "scenario": "C", "variant": "optimized", "role": spec["key"]},
        )
        opt["specialists"][spec["key"]] = agent.id
        STATE.write_text(json.dumps(state, indent=2))
        print(f"  specialist {spec['name']:24s} {spec['model']:28s} -> {agent.id}")

    if "coordinator_id" not in opt:
        coord = client.beta.agents.create(
            name="Onboarding Lead", model="claude-opus-4-7", system=COORDINATOR_SYSTEM, tools=LEAN_TOOLS,
            skills=[
                {"type": "custom", "skill_id": state["skills"]["your-firm-voice"], "version": "latest"},
                {"type": "custom", "skill_id": renderer_id, "version": "latest"},
            ],
            multiagent={
                "type": "coordinator",
                "agents": [{"type": "agent", "id": i} for i in opt["specialists"].values()],
            },
            metadata={"track": "specialist-swarm", "scenario": "C", "variant": "optimized", "role": "coordinator"},
        )
        opt["coordinator_id"] = coord.id
    STATE.write_text(json.dumps(state, indent=2))
    print(f"Optimized coordinator: {opt['coordinator_id']}")
    print("\nNext: python scenario-c/run_onboarding.py v3-optimized --optimized")


if __name__ == "__main__":
    main()
