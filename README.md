# LLM-Powered Coding Agent

An AI coding assistant built on Claude (Anthropic) that can read and write files, execute shell commands, search codebases, and run structured **Skills** (slash commands) like `/commit` and `/test`.

## Architecture

```
main.py                 Entry point (interactive & non-interactive modes)
agent/
  loop.py               Main ReAct loop — routes input, drives LLM, handles safety
  loop_interface.py     Skill driver protocol
  logger.py             Structured JSONL session logger
tools/
  base.py               BaseTool / ToolResult / ToolCall data types
  file_read.py          Read file contents (with optional line range)
  file_write.py         Create/overwrite files or apply targeted str_replace edits
  shell_execute.py      Run shell commands (with dangerous-command safety gate)
  search.py             Find files by glob or grep content by regex
skills/
  base_skill.py         BaseSkill abstract class (generator protocol)
  commit_skill.py       /commit — stage, generate message via LLM, commit
  test_skill.py         /test   — auto-detect framework, run suite, summarize failures
  __init__.py           Skill registry
```

## Setup

**Prerequisites:** Python 3.11+, an Anthropic API key.

1. **Clone / download** the project and enter the directory.

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set your API key** — create a `.env` file in the project root:
   ```
   ANTHROPIC_API_KEY=sk-ant-...
   ```
   Or export it directly:
   ```bash
   export ANTHROPIC_API_KEY=sk-ant-...   # macOS/Linux
   $env:ANTHROPIC_API_KEY="sk-ant-..."   # PowerShell
   ```

## Usage

### Interactive mode

Start a persistent chat session:

```bash
python main.py
python main.py --workspace /path/to/your/project
```

Type any task in plain English, or use a slash command:

```
You: What files are in this directory?
You: Fix the bug in utils.py where division by zero can occur
You: /commit
You: /test
You: exit
```

### Non-interactive mode

Run a single task and exit (useful for scripting):

```bash
python main.py --task "List all Python files and summarize what each one does"
python main.py -w ./my-project -t "Add docstrings to every function in main.py"
```

## Skills (slash commands)

| Command | Description |
|---------|-------------|
| `/commit [message]` | Stage all changes, auto-generate a commit message via LLM (or use your own), and create a git commit. |
| `/test [filter]` | Auto-detect the test framework (pytest, jest, make), run the suite, and return a structured summary. Optionally pass a file or test name to filter. |

## Available Tools

The agent has access to the following tools during a ReAct session:

| Tool | Description |
|------|-------------|
| `file_read` | Read file contents, optionally by line range. |
| `file_write` | Create a new file, overwrite an existing one, or apply a targeted `str_replace` edit. |
| `shell_execute` | Run a shell command in the workspace. Destructive commands require explicit confirmation. |
| `search` | Find files by glob pattern or search file contents by keyword/regex. |

## Safety

Commands flagged as potentially dangerous (e.g., `rm`, `del`, file overwrites) are **not executed automatically**. The agent pauses and asks for confirmation (`y/n`) before proceeding.

## Logs

Every session is logged to `logs/session_<timestamp>.jsonl`. Each line is a JSON record capturing LLM requests, tool calls, tool results, skill invocations, and errors.

## Adding a New Skill

1. Create `skills/my_skill.py` subclassing `BaseSkill`.
2. Implement `run(args, context)` as a generator that `yield`s `ToolCall` objects and `return`s a `SkillResult`.
3. Register it in `skills/__init__.py`:
   ```python
   from skills.my_skill import MySkill
   _SKILL_CLASSES = [..., MySkill]
   ```

The agent will expose it automatically as `/my_skill`.
