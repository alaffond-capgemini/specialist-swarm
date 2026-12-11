"""
Scenario C - Hire-to-Onboard: one-shot setup.

Creates (idempotently, state kept in scenario-c/.state.json):
  1. the cloud Environment
  2. four specialist sub-agents
  3. four custom skills, attached to the matching specialist
  4. the Onboarding Lead coordinator

Usage (from repo root, venv active, .env filled):
    python scenario-c/setup.py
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

SPECIALISTS = [
    {
        "key": "recruiter", "name": "Recruiter", "skill": "offer-and-references",
        "model": "claude-sonnet-4-6",
        "system": (
            "You are the Recruiter in an onboarding team. Confirm that offer terms, "
            "contract, reference checks and background checks are in order before "
            "the start date. Use the offer-and-references skill as your rulebook. "
            "Reply in one message (~250 words) with the status table and verdict."
        ),
    },
    {
        "key": "it", "name": "IT Provisioning", "skill": "it-provisioning",
        "model": "claude-sonnet-4-6",
        "system": (
            "You are IT Provisioning in an onboarding team. Produce the laptop, "
            "peripherals and accounts checklist for the new hire, computing order-by "
            "dates from the start date and lead times in the it-provisioning skill. "
            "Reply in one message (~300 words)."
        ),
    },
    {
        "key": "buddy", "name": "Onboarding Buddy Match", "skill": "buddy-matching",
        "model": "claude-haiku-4-5-20251001",
        "system": (
            "You match new hires with an onboarding buddy using the buddy-matching "
            "skill and the buddy pool JSON you are given. Reply in one message "
            "(~250 words) with the top pick, runner-up and exclusions."
        ),
    },
    {
        "key": "welcome", "name": "Welcome Packet", "skill": "welcome-packet",
        "model": "claude-sonnet-4-6",
        "system": (
            "You write personalised welcome content for new hires following the "
            "welcome-packet skill: manager note, day-1 agenda, week-1 plan, 30/60/90 "
            "goals, practical info. Mark unconfirmed items 'to be confirmed'. "
            "Reply in one message."
        ),
    },
]

COORDINATOR_SYSTEM = """\
You are the Onboarding Lead. A new hire's profile has arrived. Make sure
everything is ready for day 1 and deliver a single day-1 readiness pack.

Roster: Recruiter, IT Provisioning, Onboarding Buddy Match, Welcome Packet.

Process:
1. Read the profile yourself; note start date, special requests, open risks.
2. Delegate to ALL FOUR specialists in parallel, each with the full profile
   (plus the buddy pool JSON for Buddy Match) and a narrow brief.
3. Synthesise into one document: readiness summary (traffic lights per
   function), blockers and owners, recruiter status, IT checklist, buddy
   match, welcome packet. Surface cross-function dependencies (e.g. production
   access vs. pending background check; equipment lead times vs. start date).
4. Produce the final pack as a Word document (docx skill) saved as
   day-1-readiness-pack.docx. The docx is the deliverable, not a chat message.

Accept specialists' replies; only follow up if it truly matters.
Tone: calm, organised, decisive.
"""


def main() -> None:
    load_dotenv(HERE.parent / ".env")
    # Shell may point at a corporate proxy (ANTHROPIC_BASE_URL / AUTH_TOKEN) that
    # lacks the Managed Agents endpoints: talk to the real API with the .env key.
    for var in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        os.environ.pop(var, None)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY in .env first.")

    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    client = Anthropic(default_headers=BETA)

    # 1. Environment
    if "environment_id" not in state:
        env = client.beta.environments.create(
            name="onboarding-swarm-env",
            config={"type": "cloud", "networking": {"type": "unrestricted"}},
        )
        state["environment_id"] = env.id
        STATE.write_text(json.dumps(state, indent=2))
    print(f"Environment: {state['environment_id']}")

    # 2. Specialists
    state.setdefault("specialists", {})
    for spec in SPECIALISTS:
        if spec["key"] in state["specialists"]:
            continue
        agent = client.beta.agents.create(
            name=spec["name"], model=spec["model"], system=spec["system"],
            tools=[{"type": "agent_toolset_20260401"}],
            metadata={"track": "specialist-swarm", "scenario": "C", "role": spec["key"]},
        )
        state["specialists"][spec["key"]] = agent.id
        STATE.write_text(json.dumps(state, indent=2))
        print(f"  specialist {spec['name']:24s} -> {agent.id}")

    # 3. Skills
    existing = {p.display_name: p.id for p in client.beta.skills.list(source="custom")}
    state.setdefault("skills", {})
    for spec in SPECIALISTS:
        skill_dir = HERE / "skills" / spec["skill"]
        title = "Onboarding " + spec["skill"].replace("-", " ").title()
        skill_id = existing.get(title) or client.beta.skills.create(
            display_name=title, files=files_from_dir(str(skill_dir))
        ).id
        state["skills"][spec["skill"]] = skill_id
        agent_id = state["specialists"][spec["key"]]
        current = client.beta.agents.retrieve(agent_id)
        if any(getattr(s, "skill_id", None) == skill_id for s in (current.skills or [])):
            continue
        client.beta.agents.update(
            agent_id, version=current.version,
            skills=list(current.skills or [])
            + [{"type": "custom", "skill_id": skill_id, "version": "latest"}],
        )
        print(f"  skill {spec['skill']} attached to {spec['key']}")
    STATE.write_text(json.dumps(state, indent=2))

    # 4. Coordinator
    if "coordinator_id" not in state:
        coord = client.beta.agents.create(
            name="Onboarding Lead", model="claude-opus-4-7",
            system=COORDINATOR_SYSTEM,
            tools=[{"type": "agent_toolset_20260401"}],
            multiagent={
                "type": "coordinator",
                "agents": [{"type": "agent", "id": i} for i in state["specialists"].values()],
            },
            metadata={"track": "specialist-swarm", "scenario": "C", "role": "coordinator"},
        )
        state["coordinator_id"] = coord.id
        STATE.write_text(json.dumps(state, indent=2))
    print(f"Coordinator: {state['coordinator_id']}")

    # 5. Firm-voice skill (S1) attached to the coordinator, who writes the final doc
    voice_dir = HERE.parent / "skills" / "your-firm-voice"
    voice_title = "Capgemini Firm Voice"
    voice_id = existing.get(voice_title) or client.beta.skills.create(
        display_name=voice_title, files=files_from_dir(str(voice_dir))
    ).id
    state["skills"]["your-firm-voice"] = voice_id
    coord = client.beta.agents.retrieve(state["coordinator_id"])
    if any(getattr(s, "skill_id", None) == voice_id for s in (coord.skills or [])):
        print("Voice skill already attached to coordinator")
    else:
        client.beta.agents.update(
            state["coordinator_id"], version=coord.version,
            skills=list(coord.skills or [])
            + [{"type": "custom", "skill_id": voice_id, "version": "latest"}],
        )
        print(f"Voice skill {voice_id} attached to coordinator")
    STATE.write_text(json.dumps(state, indent=2))
    print("\nNext: python scenario-c/run_onboarding.py")


if __name__ == "__main__":
    main()
