"""Hark Open CLI. Commands: /project <name>, /team <goal>, /arena <modelA> <modelB> <prompt>, /memory, /plugins, /tools, /quit."""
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

try:  # Package execution: python -m agent.main
    from .core import Agent
    from .projects import ProjectStore
    from .scheduler import Scheduler, proactive_check
except ImportError:  # Documented direct execution: python main.py
    from agent.core import Agent
    from agent.projects import ProjectStore
    from agent.scheduler import Scheduler, proactive_check


def cli_approve(name, args):
    print(f"\n[approval needed] {name}\n{json.dumps(args, indent=2)[:1500]}")
    return input("Type 'y' to approve: ").strip().lower() == "y"


def main():
    if "--web" in sys.argv:
        try:
            from .web import serve
        except ImportError:
            from agent.web import serve
        serve()
        return
    if "--telegram" in sys.argv:
        try:
            from .telegram_bot import TelegramGateway
        except ImportError:
            from agent.telegram_bot import TelegramGateway
        TelegramGateway().run_forever()
        return
    projects = ProjectStore()
    active_proj = projects.get_active("cli")
    agent = Agent(approve=cli_approve, projects=projects, project_name=active_proj)
    if os.getenv("PROACTIVE_MINUTES"):
        sch = Scheduler()
        sch.add(
            "proactive",
            int(os.environ["PROACTIVE_MINUTES"]) * 60,
            lambda: proactive_check(Agent(memory=agent.memory), lambda m: print(f"\n[heads-up] {m}\n> ", end="")),
        )
        sch.start()
    print("Hark Open ready. /project <name>, /tools, /plugins, /memory, /team, /arena, /quit")
    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line == "/quit":
            break
        try:
            if line.startswith("/project"):
                parts = line.split(maxsplit=1)
                if len(parts) == 2 and parts[1].strip():
                    agent.load_project(parts[1].strip())
                    print(f"Active project: {agent.project_name}")
                else:
                    print(f"Active project: {agent.project_name or '(none)'}")
            elif line == "/tools":
                print(", ".join(agent.tools.names()))
            elif line == "/plugins":
                print("\n".join(agent.tools.plugin_tools) or "(no plugins enabled)")
                for w in agent.tools.warnings:
                    print("warning:", w)
            elif line == "/memory":
                print("\n".join(f"- {f}" for f in agent.memory.all_facts()) or "(empty)")
            elif line.startswith("/team "):
                try:
                    from .subagents import Orchestrator
                except ImportError:
                    from agent.subagents import Orchestrator
                print(Orchestrator(agent.llm).delegate(line[6:]))
            elif line.startswith("/arena "):
                try:
                    from .arena import Arena
                except ImportError:
                    from agent.arena import Arena
                a, b, prompt = line[7:].split(" ", 2)
                r = Arena().compare(prompt, a, b)
                print(f"Winner: {r['winner']}\n{r['verdict']}")
            else:
                print(agent.run(line))
        except Exception as e:
            print(f"Error: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
