"""
Build the data file for the Avengers swarm viewer (scenario-c/ui/index.html).

No new run: reads the events of the recorded sessions (read-only API calls),
computes the timing KPIs, and extracts the firm-voice jokes from each Word doc.

    before = outputs/v2-firm-voice   (original roster)
    after  = outputs/v3-optimized    (optimized roster)

Usage (from repo root):
    python scenario-c/build_ui.py
"""

import html
import json
import os
import re
import zipfile
from datetime import datetime
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

HERE = Path(__file__).parent
UI = HERE / "ui"
RUNS = {"before": "v2-firm-voice", "after": "v3-optimized"}
JOKE_RE = re.compile(r"cape|mission|assembl|runbook|h[ée]ro|avenger|super-?h", re.I)
# Lines added by the pack-renderer theme are formatting, not jokes written by the agents.
TEMPLATE_RE = re.compile(r"AVENGERS ONBOARDING INITIATIVE|S\.H\.I\.E\.L\.D\.|^The squad:|^★", re.I)
KEEP = {
    "user.message", "session.thread_created", "session.thread_status_running",
    "session.thread_status_idle", "agent.thread_message_sent", "agent.thread_message_received",
    "agent.tool_use", "agent.message", "span.model_request_start", "span.model_request_end",
    "session.status_idle",
}


def attr(obj, *names):
    for n in names:
        v = getattr(obj, n, None)
        if v not in (None, ""):
            return v
    return None


def text_of(ev) -> str:
    return " ".join(
        getattr(b, "text", "") or "" for b in (getattr(ev, "content", None) or [])
    ).strip()


def when(ev):
    v = attr(ev, "processed_at", "created_at")
    return datetime.fromisoformat(v) if isinstance(v, str) else v


def tool_detail(ev) -> str:
    inp = getattr(ev, "input", None) or {}
    if not isinstance(inp, dict):
        inp = getattr(inp, "__dict__", {}) or {}
    return str(inp.get("command") or inp.get("file_path") or inp.get("path") or "")[:90]


def docx_text(path: Path) -> list[str]:
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    return [
        html.unescape("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p))).strip()
        for p in xml.split("</w:p>")
    ]


def short_model(m) -> str:
    m = getattr(m, "id", m) or ""
    m = re.sub(r"^claude-", "", str(m))
    m = re.sub(r"-\d{8}$", "", m)
    m = re.sub(r"-(\d+)-(\d+)$", r" \1.\2", m)
    return m[:1].upper() + m[1:]


def roster_models(client, coordinator_id: str, specialists: dict) -> dict:
    out = {}
    for agent_id in [coordinator_id, *specialists.values()]:
        a = client.beta.agents.retrieve(agent_id)
        out[a.name] = short_model(a.model)
    return out


def run_data(client, label: str, models: dict) -> dict | None:
    meta_path = HERE / "outputs" / label / "run-meta.json"
    if not meta_path.exists():
        print(f"  (skip {label}: no run-meta.json)")
        return None
    meta = json.loads(meta_path.read_text())
    sid = meta["session_id"]
    usage = client.beta.sessions.retrieve(sid).model_dump(mode="json").get("usage") or {}
    raw = sorted((e for e in client.beta.sessions.events.list(sid) if when(e)), key=when)
    t0 = when(raw[0])

    events, starts, coord_requests, specialists, briefs = [], {}, [], {}, []
    tool_calls, total, user_chars = 0, None, 0
    for e in raw:
        o = round((when(e) - t0).total_seconds(), 2)
        if e.type not in KEEP:
            continue
        item = {"o": o, "type": e.type}
        for key, names in (("agent", ("agent_name",)), ("to", ("to_agent_name",)), ("from", ("from_agent_name",))):
            v = attr(e, *names)
            if v:
                item[key] = v
        txt = text_of(e)
        if txt:
            item["text"], item["len"] = txt[:300], len(txt)
        if e.type == "user.message":
            user_chars = len(txt)
        elif e.type == "span.model_request_start":
            starts[e.id] = o
        elif e.type == "span.model_request_end":
            mu = getattr(e, "model_usage", None)
            item["out"] = int(getattr(mu, "output_tokens", 0) or 0)
            item["start"] = starts.get(attr(e, "model_request_start_id"), o)
            coord_requests.append({"start": item["start"], "end": o, "out": item["out"]})
        elif e.type == "agent.thread_message_sent":
            specialists.setdefault(item["to"], {})["start"] = o
            briefs.append(len(txt))
        elif e.type == "agent.thread_message_received":
            specialists.setdefault(item["from"], {})["end"] = o
        elif e.type == "agent.tool_use":
            tool_calls += 1
            item["tool"] = attr(e, "name")
            item["detail"] = tool_detail(e)
        elif e.type == "session.status_idle":
            total = o
        events.append(item)

    for s in specialists.values():
        if "start" in s and "end" in s:
            s["dur"] = round(s["end"] - s["start"], 1)
    done = {k: v for k, v in specialists.items() if "dur" in v}
    crit_name = max(done, key=lambda k: done[k]["dur"]) if done else None
    total = total if total is not None else events[-1]["o"]
    last_reply = max((v["end"] for v in done.values()), default=total)

    docx = HERE / "outputs" / label / "day-1-readiness-pack.docx"
    lines = docx_text(docx) if docx.exists() else []
    jokes = [l for l in dict.fromkeys(lines) if l and JOKE_RE.search(l) and not TEMPLATE_RE.search(l)]
    cost = (usage.get("list_cost") or {}).get("amount")
    cache_creation = sum((usage.get("cache_creation") or {}).values())

    return {
        "label": label, "session_id": sid, "optimized": meta.get("optimized", False),
        "models": models, "events": events, "specialists": specialists, "jokes": jokes,
        "docx": str(docx.relative_to(HERE)),
        "kpi": {
            "total_s": round(total, 1),
            "first_delegation_s": round(min((v["start"] for v in specialists.values() if "start" in v), default=0), 1),
            "fanout_s": round(max((v["start"] for v in specialists.values() if "start" in v), default=0), 1),
            "last_reply_s": round(last_reply, 1),
            "synthesis_s": round(total - last_reply, 1),
            "critical": {"name": crit_name, "dur": done[crit_name]["dur"] if crit_name else 0},
            "coord_requests": coord_requests,
            "coord_output_tokens": sum(r["out"] for r in coord_requests),
            "tool_calls": tool_calls,
            "brief_chars_avg": round(sum(briefs) / len(briefs)) if briefs else 0,
            "user_message_chars": user_chars,
            "output_tokens": usage.get("output_tokens"),
            "cache_read_tokens": usage.get("cache_read_input_tokens"),
            "cache_creation_tokens": cache_creation,
            "cost_usd": round(int(cost) / 100, 2) if cost and str(cost).isdigit() else None,
            "words": sum(len(l.split()) for l in lines),
        },
    }


def main() -> None:
    load_dotenv(HERE.parent / ".env")
    for var in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        os.environ.pop(var, None)
    state = json.loads((HERE / ".state.json").read_text())
    client = Anthropic()

    rosters = {"before": (state["coordinator_id"], state["specialists"])}
    if "optimized" in state:
        rosters["after"] = (state["optimized"]["coordinator_id"], state["optimized"]["specialists"])

    data = {"runs": {}}
    for key, label in RUNS.items():
        if key not in rosters:
            continue
        run = run_data(client, label, roster_models(client, *rosters[key]))
        if run:
            data["runs"][key] = run
            k = run["kpi"]
            print(f"{key:6s} {label:14s} total={k['total_s']}s first_deleg={k['first_delegation_s']}s "
                  f"critical={k['critical']} synthesis={k['synthesis_s']}s opus_out={k['coord_output_tokens']} "
                  f"out={k['output_tokens']} cost=${k['cost_usd']} words={k['words']} jokes={len(run['jokes'])}")

    UI.mkdir(exist_ok=True)
    (UI / "data.js").write_text(
        "window.SWARM = " + json.dumps(data, ensure_ascii=False) + ";", encoding="utf-8"
    )
    print(f"wrote {UI / 'data.js'}")


if __name__ == "__main__":
    main()
