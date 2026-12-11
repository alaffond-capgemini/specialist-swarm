"""
Scenario C - run the onboarding swarm for the synthetic new hire and download
the day-1 readiness pack into scenario-c/outputs/.

Usage (from repo root):
    python scenario-c/run_onboarding.py
"""

import json
import os
import sys
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

HERE = Path(__file__).parent
# Optional label keeps each run's documents apart: python run_onboarding.py v2-firm-voice
OUTPUT_DIR = HERE / "outputs" / (sys.argv[1] if len(sys.argv) > 1 else "latest")
INPUTS = [
    HERE / "synthetic-data" / "new-hire-profile.md",
    HERE / "synthetic-data" / "buddy-pool.json",
]


def main() -> None:
    load_dotenv(HERE.parent / ".env")
    # Shell may point at a corporate proxy (ANTHROPIC_BASE_URL / AUTH_TOKEN) that
    # lacks the Managed Agents endpoints: talk to the real API with the .env key.
    for var in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        os.environ.pop(var, None)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY in .env first.")
    state_path = HERE / ".state.json"
    if not state_path.exists():
        raise SystemExit("Run scenario-c/setup.py first.")
    state = json.loads(state_path.read_text())

    client = Anthropic()
    context = "\n\n".join(
        f"=====  DOCUMENT: {p.name}  =====\n{p.read_text(encoding='utf-8')}" for p in INPUTS
    )
    session = client.beta.sessions.create(
        agent=state["coordinator_id"],
        environment_id=state["environment_id"],
        title="Onboarding - Camille Durand",
    )
    state["last_session_id"] = session.id
    state_path.write_text(json.dumps(state, indent=2))

    message = (
        "A new hire starts soon. Run the standard onboarding process: read the "
        "profile, delegate to all four specialists in parallel, synthesise, and "
        "produce the day-1 readiness pack as a Word document.\n\n" + context
    )

    print("=== EVENT STREAM ===\n")
    parts: list[str] = []
    with client.beta.sessions.events.stream(session.id) as stream:
        client.beta.sessions.events.send(
            session.id,
            events=[{"type": "user.message", "content": [{"type": "text", "text": message}]}],
        )
        for event in stream:
            t = event.type
            if t == "session.thread_created":
                print(f"  [thread spawned]  {event.agent_name}", flush=True)
            elif t == "session.thread_status_running":
                print(f"  [thread running]  {getattr(event, 'agent_name', '?')}", flush=True)
            elif t == "agent.thread_message_sent":
                print(f"  [delegate ->]     {event.to_agent_name}", flush=True)
            elif t == "agent.thread_message_received":
                print(f"  [reply <-]        {event.from_agent_name}", flush=True)
            elif t == "agent.message":
                for block in event.content:
                    if getattr(block, "type", None) == "text":
                        parts.append(block.text)
                        print(block.text, end="", flush=True)
            elif t == "agent.tool_use":
                print(f"\n  [tool: {getattr(event, 'name', '?')}]", flush=True)
            elif t == "session.status_idle":
                print("\n\n[swarm finished]")
                break

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "coordinator-transcript.txt").write_text("".join(parts), encoding="utf-8")

    files = client.beta.files.list(scope_id=session.id, betas=["managed-agents-2026-04-01"])
    for f in files.data:
        out = OUTPUT_DIR / f.filename
        client.beta.files.download(f.id).write_to_file(str(out))
        print(f"  downloaded {f.filename} -> {out}")
    if not files.data:
        print("  (no files produced)")
    print(f"\nSession: https://platform.claude.com/sessions/{session.id}")


if __name__ == "__main__":
    main()
