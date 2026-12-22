#!/usr/bin/env python3
"""hark.py - command-line entry for the B33KO x Hark Open suite.

It parses flags and hands off to the existing logic in main.py and agent/*.

  python hark.py                     interactive chat (same as `chat`)
  python hark.py chat [-m TEXT]      chat; -m runs one message and exits
  python hark.py --provider mock ... deterministic offline MOCK provider (labelled)
  python hark.py --web | --serve     dashboard HTTP API (127.0.0.1, token on /api/*)
  python hark.py --tick              one scheduler pass (recover + run due jobs), exit
  python hark.py --scheduler         standing scheduler loop (SQLite jobs + run history)
  python hark.py --telegram          Telegram gateway
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PROVIDERS_HELP = ("mock (offline, deterministic, labelled MOCK), ollama (default), groq, "
                  "openrouter, gemini, cloudflare. Same as env LLM_PROVIDER.")


def build_parser():
    p = argparse.ArgumentParser(
        prog="hark.py",
        description="B33KO x Hark Open. Offline-tested only; no external service has "
                    "been contacted. Use --provider mock for offline end-to-end runs.")
    p.add_argument("--provider", metavar="NAME", help=PROVIDERS_HELP)
    p.add_argument("--model", metavar="MODEL", help="model name for the provider (LLM_MODEL)")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--web", "--serve", dest="serve", action="store_true",
                      help="run the dashboard HTTP API (HARK_HOST/HARK_PORT, HARK_API_TOKEN)")
    mode.add_argument("--tick", action="store_true",
                      help="run one scheduler pass and exit (prints JSON)")
    mode.add_argument("--scheduler", action="store_true",
                      help="run the standing scheduler loop (Ctrl-C to stop)")
    mode.add_argument("--telegram", action="store_true", help="run the Telegram gateway")
    p.add_argument("--poll", type=float, default=float(os.getenv("HARK_SCHED_POLL", "5")),
                   help="scheduler poll interval in seconds (default 5)")
    p.add_argument("--max-ticks", type=int, default=None, help=argparse.SUPPRESS)
    sub = p.add_subparsers(dest="command")
    chat = sub.add_parser("chat", help="interactive chat (default)")
    chat.add_argument("-m", "--message", help="send one message, print the reply, exit")
    chat.add_argument("--project", help="project thread to use (persists across restarts)")
    return p


def apply_provider(args):
    if args.provider:
        os.environ["LLM_PROVIDER"] = args.provider.strip().lower()
        os.environ.pop("LLM_FALLBACK", None)  # an explicit provider overrides the chain
    if args.model:
        os.environ["LLM_MODEL"] = args.model
    if os.getenv("LLM_PROVIDER", "").lower() == "mock":
        print("[provider: MOCK - deterministic offline stub, not a real model]",
              file=sys.stderr)


def one_shot(message, project=None):
    from agent.core import Agent
    from agent.project_bridge import ProjectBridge
    agent = Agent()  # approvals deny by default in one-shot mode
    bridge = ProjectBridge(agent.memory)
    proj = bridge.open(project or bridge.active("cli"), scope="cli")
    agent.history = bridge.history(proj, 20)
    bridge.add(proj, "user", message)
    reply = agent.run(message)
    bridge.add(proj, "assistant", reply)
    print(reply)
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    apply_provider(args)
    import main as legacy  # loads .env, defines the CLI loop and scheduler wiring
    if args.serve:
        legacy.serve_with_scheduler()  # standing scheduler attached (/api/scheduler)
        return 0
    if args.telegram:
        from agent.telegram_bot import TelegramGateway
        TelegramGateway().run_forever()
        return 0
    if args.tick or args.scheduler:
        from agent.memory import Memory
        mem = Memory()
        sch = legacy.build_standing_scheduler(mem, notify=lambda m: print(m, file=sys.stderr))
        if args.tick:
            rec = sch.recover(takeover=True)
            ran = sch.tick()
            print(json.dumps({"recovered": rec, "ran": ran,
                              "jobs": [{k: j[k] for k in ("name", "kind", "status", "next_run",
                                                          "last_error")} for j in sch.jobs()]}))
            return 0
        print(f"Standing scheduler on {sch.db_path} (owner {sch.owner}); Ctrl-C to stop.",
              file=sys.stderr)
        try:
            sch.run_forever(poll_seconds=args.poll, max_ticks=args.max_ticks)
        except KeyboardInterrupt:
            sch.stop()
        return 0
    if args.command == "chat" and args.message:
        return one_shot(args.message, args.project)
    if args.command == "chat" and args.project:
        from agent.project_bridge import ProjectBridge
        from agent.memory import Memory
        ProjectBridge(Memory()).open(args.project, scope="cli")
    legacy.run_cli()
    return 0


if __name__ == "__main__":
    sys.exit(main())
