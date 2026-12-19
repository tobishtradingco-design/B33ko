"""Hark Open CLI. Commands: /project <n> /team <goal> /arena <a> <b> <prompt> /memory /tools /quit
Run with --telegram for the gateway, --serve for the dashboard API."""
import json
import sys
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    import os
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


def cli_approve(name, args):
    print(f"\n[approval needed] {name}\n{json.dumps(args, indent=2)[:1500]}")
    return input("Type 'y' to approve: ").strip().lower() == "y"


USAGE = """usage: python main.py [--serve | --telegram | --help]

  (no flag)   interactive CLI (needs an LLM endpoint, default local Ollama)
  --serve     dashboard HTTP API on HARK_HOST:HARK_PORT (default 127.0.0.1:8787;
              HARK_API_TOKEN required for /api/*)
  --telegram  Telegram gateway (needs TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_IDS)
  --help, -h  show this message and exit

CLI commands: /project <name>  /team <goal>  /arena <modelA> <modelB> <prompt>
              /memory  /tools  /quit
Tests (offline, no model needed): python -m unittest discover -s tests"""


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(USAGE)
        return
    if "--telegram" in sys.argv:
        from agent.telegram_bot import TelegramGateway
        TelegramGateway().run_forever()
        return
    if "--serve" in sys.argv:
        from agent.web import serve
        serve()
        return
    agent = Agent(approve=cli_approve)
    project = "default"
    agent.memory.project_get_or_create(project)
    print("Startup summary:\n" + agent.memory.startup_summary())
    import os
    if os.getenv("PROACTIVE_MINUTES"):
        sch = Scheduler()
        sch.add("proactive", int(os.environ["PROACTIVE_MINUTES"]) * 60,
                lambda: proactive_check(Agent(memory=agent.memory),
                                        lambda m: print(f"\n[heads-up] {m}\n> ", end="")))
        sch.start()
    print("Hark Open ready. /project <name>, /tools, /memory, /team, /arena, /quit")
    while True:
        try:
            line = input(f"[{project}]> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line == "/quit":
            break
        try:
            if line == "/tools":
                print(", ".join(agent.tools.names()))
            elif line == "/memory":
                print("\n".join(f"- {f}" for f in agent.memory.all_facts()) or "(empty)")
            elif line.startswith("/project"):
                project = (line.partition(" ")[2].strip() or "default").lower().replace(" ", "-")
                agent.memory.project_get_or_create(project)
                print(f"Project '{project}':")
                for m in agent.memory.project_messages(project, 10):
                    print(f"  {m['role']}: {m['content'][:160]}")
            elif line.startswith("/team "):
                from agent.subagents import Orchestrator
                print(Orchestrator(agent.llm).delegate(line[6:]))
            elif line.startswith("/arena "):
                from agent.arena import Arena
                a, b, prompt = line[7:].split(" ", 2)
                r = Arena().compare(prompt, a, b)
                print(f"Winner: {r['winner']}\n{r['verdict']}")
            else:
                agent.memory.project_add_message(project, "user", line)
                reply = agent.run(line)
                agent.memory.project_add_message(project, "assistant", reply)
                print(reply)
        except Exception as e:
            print(f"Error: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
