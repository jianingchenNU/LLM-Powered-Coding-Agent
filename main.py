import os
import sys
import argparse
from agent.loop import AgentLoop
from dotenv import load_dotenv
load_dotenv()

def main():
    parser = argparse.ArgumentParser(description="LLM-Powered Coding Agent")
    parser.add_argument(
        "--workspace", "-w",
        default=".",
        help="Working directory for the agent (default: current directory)"
    )
    parser.add_argument(
        "--task", "-t",
        default=None,
        help="Run a single task non-interactively and exit"
    )
    args = parser.parse_args()

    # Check API key
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY environment variable not set.")
        print("  export ANTHROPIC_API_KEY=sk-ant-...")
        sys.exit(1)

    agent = AgentLoop(workspace=args.workspace)

    if args.task:
        # Non-interactive mode: run a single task then exit
        result = agent.step(args.task)
        print(f"\nResult:\n{result}")
    else:
        # Interactive mode
        agent.run_interactive()

if __name__ == "__main__":
    main()