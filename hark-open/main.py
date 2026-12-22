"""Hark Open CLI. Commands: /project <n> /team <goal> /arena <a> <b> <prompt> /memory /tools /quit
Run with --telegram for the gateway, --serve for the dashboard API."""
import json
import os
import sys
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    try:
        for line in open(".env"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    except FileNotFoundError:
        pass
from agent.core import Agent
from agent.scheduler import Scheduler, proactive_check
from agent.project_bridge import ProjectBridge


def cli_approve(name, args):
    print(f"\n[approval needed] {name}\n{json.dumps(args, indent=2)[:1500]}")
    return input("Type 'y' to approve: ").strip().lower() == "y"


USAGE = """usage: python main.py [--serve | --telegram | --help]
       (preferred entry: python hark.py --help; adds --provider, --tick, --scheduler)

  (no flag)   interactive CLI (needs an LLM endpoint, default local Ollama)
  --serve     dashboard HTTP API on HARK_HOST:HARK_PORT (default 127.0.0.1:8787;
              HARK_API_TOKEN required for /api/*), with the standing scheduler
              attached (HARK_SERVE_SCHEDULER=0 to leave it to a separate process)
  --telegram  Telegram gateway (needs TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_IDS)
  --help, -h  show this message and exit

CLI commands: /project <name>  /team <goal>  /arena <modelA> <modelB> <prompt>
              /memory  /tools  /quit
Offline end-to-end run: python hark.py --provider mock chat -m "hello"  (MOCK replies)
Tests (offline, no model needed): python -m unittest discover -s tests  or  python build.py"""


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(USAGE)
        return
    if "--telegram" in sys.argv:
        from agent.telegram_bot import TelegramGateway
        TelegramGateway().run_forever()
        return
    if "--serve" in sys.argv:
        serve_with_scheduler()
        return
    run_cli()


def build_standing_scheduler(memory, notify=print):
    """StandingScheduler sharing the agent's memory, with the built-in jobs:
    job-queue (drain queue_add/cron_add/api jobs every HARK_QUEUE_SECONDS, default 30)
    and proactive (every PROACTIVE_MINUTES when set)."""
    from agent.standing_scheduler import StandingScheduler
    sch = StandingScheduler(memory=memory, notify=notify,
                            agent_factory=lambda: Agent(memory=memory, unattended=True))
    sch.add_job("job-queue", int(os.getenv("HARK_QUEUE_SECONDS", "30")), kind="job_queue")
    if os.getenv("PROACTIVE_MINUTES"):
        sch.add_job("proactive", int(os.environ["PROACTIVE_MINUTES"]) * 60, kind="proactive")
    return sch


def build_serve_backend(memory=None, start=False):
    """Backend for --serve with the standing scheduler attached, so /api/scheduler reports
    it. HARK_SERVE_SCHEDULER=0 leaves it detached (use when a separate
    `hark.py --scheduler` process, e.g. the compose scheduler profile, owns the jobs).
    start=True runs the scheduler loop in a daemon thread."""
    import threading
    from agent.memory import Memory
    from agent.web import Backend
    memory = memory or Memory()
    sch = None
    if os.getenv("HARK_SERVE_SCHEDULER", "1") != "0":
        sch = build_standing_scheduler(memory, notify=lambda m: print(m, file=sys.stderr))
        if start:
            poll = float(os.getenv("HARK_SCHEDULER_POLL", "5"))
            # takeover=False: only reclaim jobs whose lease expired, never steal a job a
            # separate `hark.py --scheduler` process is running right now.
            threading.Thread(target=sch.run_forever,
                             kwargs={"poll_seconds": poll, "takeover": False},
                             name="hark-scheduler", daemon=True).start()
    return Backend(memory=memory, scheduler=sch)


def serve_with_scheduler():
    from agent.web import serve
    backend = build_serve_backend(start=True)
    try:
        serve(backend=backend)
    finally:
        if backend.scheduler is not None:
            backend.scheduler.stop()


def handle_line(agent, bridge, project, line, out=print):
    """One CLI line. Returns (project, keep_going)."""
    if line == "/quit":
        return project, False
    try:
        if line == "/tools":
            out(", ".join(agent.tools.names()))
        elif line == "/memory":
            out("\n".join(f"- {f}" for f in agent.memory.all_facts()) or "(empty)")
        elif line.startswith("/project"):
            project = bridge.open(line.partition(" ")[2].strip() or "default", scope="cli")
            agent.history = bridge.history(project, 20)
            out(f"Project '{project}':")
            for m in bridge.recent(project, 10):
                out(f"  {m['role']}: {m['content'][:160]}")
        elif line.startswith("/team "):
            from agent.subagents import Orchestrator
            out(Orchestrator(agent.llm).delegate(line[6:]))
        elif line.startswith("/arena "):
            from agent.arena import Arena
            parts = line[7:].split(" ", 2)
            if len(parts) < 3:
                out("usage: /arena <providerA:modelA> <providerB:modelB> <prompt>")
            else:
                a, b, prompt = parts
                r = Arena(judge=agent.llm).compare(prompt, a, b)
                out(f"Winner: {r['winner']}\n{r['verdict']}")
        else:
            bridge.add(project, "user", line)
            reply = agent.run(line)
            bridge.add(project, "assistant", reply)
            out(reply)
    except Exception as e:
        out(f"Error: {type(e).__name__}: {e}")
    return project, True


def run_cli(agent=None, input_fn=input, out=print, lines=None):
    """Interactive CLI. The active project is kept in ProjectStore (scope 'cli'), so a
    restart resumes the same thread. `lines` runs a fixed list instead of reading input."""
    agent = agent or Agent(approve=cli_approve)
    bridge = ProjectBridge(agent.memory)
    project = bridge.open(bridge.active("cli"), scope="cli")
    agent.history = bridge.history(project, 20)
    out("Startup summary:\n" + agent.memory.startup_summary())
    sch = None
    if os.getenv("PROACTIVE_MINUTES") and lines is None:
        sch = Scheduler()
        sch.add("proactive", int(os.environ["PROACTIVE_MINUTES"]) * 60,
                lambda: proactive_check(Agent(memory=agent.memory),
                                        lambda m: out(f"\n[heads-up] {m}\n> ")))
        sch.start()
    out(f"Hark Open ready (project '{project}'). /project <name>, /tools, /memory, /team, /arena, /quit")
    feed = iter(lines) if lines is not None else None
    while True:
        try:
            line = next(feed) if feed is not None else input_fn(f"[{project}]> ")
        except (EOFError, KeyboardInterrupt, StopIteration):
            break
        line = line.strip()
        if not line:
            continue
        project, go = handle_line(agent, bridge, project, line, out)
        if not go:
            break
    if sch:
        sch.stop()
    return project

if __name__ == "__main__":
    main()
