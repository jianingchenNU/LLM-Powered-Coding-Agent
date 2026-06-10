from __future__ import annotations

import os
import anthropic

from tools.base import ToolCall, ToolResult, StepResult, SkillResult
from tools import get_tool_registry, get_all_tools
from skills import get_skill_registry, get_skill_manifests
from skills.base_skill import BaseSkill
from agent.logger import AgentLogger

# ── Constants ────────────────────────────────────────────────────────

MAX_REACT_STEPS = 20
MODEL = "claude-sonnet-4-6"
SYSTEM_PROMPT_TEMPLATE = """You are an expert coding agent with access to tools for reading/writing files, executing shell commands, and searching codebases.

Your workspace is: {workspace}

## Environment
- OS: Windows. Use Windows shell commands (dir, type, copy) instead of Linux commands (find, cat, cp).

## Available Skills (slash commands)
{skill_list}

## Behavior Rules
1. Always think step-by-step before acting.
2. Use the minimum number of tool calls needed to complete the task.
3. After completing a task, give a concise summary of what you did and the outcome.
4. If a task is ambiguous, ask for clarification rather than guessing.
5. If you encounter an error, diagnose it and attempt a fix before giving up.
6. Never delete files or run destructive commands without explicit user instruction.

## Response Format
- For simple answers that need no tools: respond directly.
- For tasks requiring tools: use tools, then summarize the result.
- Always end with a clear statement of what was accomplished or why you stopped.
"""


# ── Skill driver (moved from loop_interface.py; this is the real implementation) ──

def execute_skill(
    skill: BaseSkill,
    args: str,
    context: dict,
    tool_registry: dict,
    confirm_dangerous,
    logger: AgentLogger,
) -> SkillResult:
    """
    Standard implementation that drives the Skill generator.
    Corresponds to the interface defined in loop_interface.py.
    """
    gen = skill.run(args, context)
    step_result: StepResult | None = None
    step_index = 0

    try:
        while True:
            # Drive the generator
            try:
                tool_call: ToolCall = gen.send(step_result)
            except StopIteration as e:
                return e.value  # Skill finished normally

            logger.log_tool_call(tool_call.tool_name, tool_call.tool_input, f"skill_step_{step_index}")

            # Look up tool
            tool = tool_registry.get(tool_call.tool_name)
            if tool is None:
                tool_result = ToolResult(
                    success=False,
                    output=f"Error: Tool '{tool_call.tool_name}' not found."
                )
            else:
                tool_result = tool.execute(**tool_call.tool_input)

                # Safety layer
                if tool_result.is_dangerous:
                    logger.log_safety_prompt(tool_call.tool_name, tool_call.tool_input)
                    confirmed = confirm_dangerous(
                        f"\n⚠️  Dangerous operation requested by skill '{skill.name}':\n"
                        f"   Tool   : {tool_call.tool_name}\n"
                        f"   Input  : {tool_call.tool_input}\n"
                        f"   Reason : {tool_call.reason}\n"
                        f"Confirm? (y/n): "
                    )
                    if not confirmed:
                        return SkillResult(
                            success=False,
                            summary=f"Skill '{skill.name}' aborted: user declined dangerous action at step {step_index + 1}.",
                            error="User declined."
                        )
                    # Re-execute with force=True after user confirmation
                    tool_result = tool.execute(**tool_call.tool_input, force=True)

            logger.log_tool_result(
                tool_call.tool_name,
                tool_result.success,
                tool_result.output,
                tool_result.is_dangerous
            )

            step_result = StepResult(
                tool_call=tool_call,
                tool_result=tool_result,
                step_index=step_index
            )
            step_index += 1

    except Exception as e:
        logger.log_error("Unexpected error in execute_skill", e)
        return SkillResult(
            success=False,
            summary=f"Skill '{skill.name}' crashed: {e}",
            error=str(e)
        )


# ── Agent Loop main class ────────────────────────────────────────────

class AgentLoop:
    """
    Main control loop. Responsibilities:
      1. Parse user input → route to a Skill or ReAct
      2. Maintain the Anthropic messages list (multi-turn conversation state)
      3. Drive the ReAct loop until stop_reason == "end_turn"
      4. Centrally handle Safety confirmation
      5. Record all logs
    """

    def __init__(self, workspace: str = ".", session_id: str = None):
        self.workspace = os.path.abspath(workspace)
        self.client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
        self.tool_registry = get_tool_registry()
        self.skill_registry = get_skill_registry()
        self.logger = AgentLogger(session_id=session_id)

        # Anthropic messages list, accumulated across turns
        # Format: [{"role": "user"|"assistant", "content": str | list}, ...]
        self.messages: list[dict] = []

        # Pre-computed to avoid rebuilding on every loop iteration
        self._anthropic_tools = [t.to_anthropic_tool() for t in get_all_tools()]
        self._system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            workspace=self.workspace,
            skill_list=self._format_skill_list()
        )

    # Public interface

    def run_interactive(self):
        """Start an interactive CLI session, accepting user input until exit."""
        print(f"\n🤖 Coding Agent ready. Workspace: {self.workspace}")
        print(f"   Skills: {', '.join('/' + n for n in self.skill_registry)}")
        print(f"   Type 'exit' or 'quit' to stop.\n")

        while True:
            try:
                user_input = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n[Agent] Session ended.")
                break

            if not user_input:
                continue
            if user_input.lower() in {"exit", "quit", "q"}:
                print("[Agent] Goodbye.")
                break

            self.step(user_input)

    def step(self, user_input: str) -> str:
        """
        Process a single user input and return the agent's final text reply.
        This is the interface for external callers (e.g., Web UI, tests).
        """
        self.logger.log_user_input(user_input)

        # Route
        if user_input.startswith("/"):
            response = self._handle_skill(user_input)
        else:
            response = self._handle_react(user_input)

        return response

    # ── Routing layer ────────────────────────────────────────────────

    def _handle_skill(self, user_input: str) -> str:
        """Parse /command args and execute the corresponding Skill."""
        # Split: "/commit fix login bug" → name="commit", args="fix login bug"
        parts = user_input[1:].split(maxsplit=1)
        skill_name = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        skill = self.skill_registry.get(skill_name)
        if skill is None:
            available = ", ".join("/" + n for n in self.skill_registry)
            msg = f"Unknown skill '/{skill_name}'. Available: {available}"
            print(f"[Agent] {msg}")
            return msg

        self.logger.log_skill_call(skill_name, args)

        context = self._build_context()
        result: SkillResult = execute_skill(
            skill=skill,
            args=args,
            context=context,
            tool_registry=self.tool_registry,
            confirm_dangerous=self._confirm_dangerous,
            logger=self.logger,
        )

        self.logger.log_skill_result(skill_name, result.success, result.summary)

        # Append the Skill result to conversation history so subsequent ReAct turns have context
        self.messages.append({"role": "user", "content": user_input})
        self.messages.append({"role": "assistant", "content": result.summary})

        return result.summary

    def _handle_react(self, user_input: str) -> str:
        """
        ReAct loop: Observe → Think → Act → Check → repeat.
        Strictly follows the Anthropic messages format specification.
        """
        # Observe: add user input to history
        self.messages.append({"role": "user", "content": user_input})

        final_response = ""
        steps_taken = 0

        while steps_taken < MAX_REACT_STEPS:

            # ── Think: call the LLM ──────────────────────────────────
            self.logger.log_llm_request(self.messages, self._anthropic_tools)

            try:
                response = self.client.messages.create(
                    model=MODEL,
                    max_tokens=4096,
                    system=self._system_prompt,
                    tools=self._anthropic_tools,
                    messages=self.messages,
                )
            except anthropic.APIError as e:
                self.logger.log_error("Anthropic API error", e)
                error_msg = f"API error: {e}"
                self.messages.append({"role": "assistant", "content": error_msg})
                return error_msg

            stop_reason = response.stop_reason
            content_blocks = response.content  # list of TextBlock | ToolUseBlock

            # Log
            summary = self._summarize_content(content_blocks)
            self.logger.log_llm_response(stop_reason, summary)

            # ── Append assistant reply to messages ───────────────────
            # Must store the original content list, not just the text
            # Otherwise tool_result won't match tool_use_id and the API will return an error
            self.messages.append({
                "role": "assistant",
                "content": content_blocks   # ← store list of Block objects
            })

            # ── Check: is the task complete? ─────────────────────────
            if stop_reason == "end_turn":
                # Extract plain text reply
                final_response = self._extract_text(content_blocks)
                self.logger.log_assistant_message(final_response)
                break

            # ── Act: handle tool_use ─────────────────────────────────
            if stop_reason == "tool_use":
                tool_results_content = []

                for block in content_blocks:
                    if block.type != "tool_use":
                        continue

                    tool_name = block.name
                    tool_input = block.input
                    tool_use_id = block.id

                    self.logger.log_tool_call(tool_name, tool_input, tool_use_id)

                    # Execute tool
                    tool_result = self._execute_tool(tool_name, tool_input)

                    self.logger.log_tool_result(
                        tool_name,
                        tool_result.success,
                        tool_result.output,
                        tool_result.is_dangerous
                    )

                    # Build a tool_result block; id must correspond to the tool_use block
                    tool_results_content.append({
                        "type": "tool_result",
                        "tool_use_id": tool_use_id,
                        "content": tool_result.output,
                        # Anthropic spec: is_error field for tool_result
                        **({"is_error": True} if not tool_result.success else {})
                    })

                # Append all tool_results as a single user message
                # This is the canonical Anthropic format for multi-tool calls
                self.messages.append({
                    "role": "user",
                    "content": tool_results_content
                })

                steps_taken += 1
                continue  # back to Observe
            if stop_reason == "max_tokens":
                # Unfinished tool_use blocks must be patched with tool_result, otherwise the next request returns 400
                orphan_results = []
                for block in content_blocks:
                    if block.type == "tool_use":
                        orphan_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": "Response truncated due to max_tokens. Please retry.",
                            "is_error": True,
                        })
                if orphan_results:
                    self.messages.append({"role": "user", "content": orphan_results})

                self.logger.log_error(f"max_tokens reached, patched {len(orphan_results)} orphan tool_use blocks")
                final_response = "Response was too long and got cut off. Please try a shorter or more specific request."
                self.messages.append({"role": "assistant", "content": final_response})
                break            

            # Other stop_reason values
            self.logger.log_error(f"Unexpected stop_reason: {stop_reason}")
            final_response = self._extract_text(content_blocks) or f"[Stopped: {stop_reason}]"
            break

        else:
            # Exceeded maximum steps
            final_response = (
                f"[Agent] Reached maximum steps ({MAX_REACT_STEPS}). "
                "Task may be incomplete. Please break it into smaller steps."
            )
            self.logger.log_error(f"Max steps ({MAX_REACT_STEPS}) exceeded")
            # Also add the truncation message to history for consistency
            self.messages.append({"role": "assistant", "content": final_response})

        return final_response

    # ── Tool execution layer (including Safety) ───────────────────────

    def _execute_tool(self, tool_name: str, tool_input: dict) -> ToolResult:
        """
        Look up and execute a tool, handling Safety confirmation.
        All tool executions in the ReAct path go through here.
        """
        tool = self.tool_registry.get(tool_name)
        if tool is None:
            return ToolResult(
                success=False,
                output=f"Error: Unknown tool '{tool_name}'. Available: {list(self.tool_registry.keys())}"
            )

        result = tool.execute(**tool_input)

        # Safety layer: dangerous operations require confirmation
        if result.is_dangerous:
            self.logger.log_safety_prompt(tool_name, tool_input)
            confirmed = self._confirm_dangerous(
                f"\n⚠️  Dangerous operation requested:\n"
                f"   Tool  : {tool_name}\n"
                f"   Input : {tool_input}\n"
                f"Confirm? (y/n): "
            )
            if not confirmed:
                return ToolResult(
                    success=False,
                    output="Action cancelled by user."
                )

            result = tool.execute(**tool_input, force=True)


        return result

    def _build_context(self) -> dict:
        """Build the context dict injected into Skills."""
        return {
            "workspace": self.workspace,
            "conversation_history": self.messages.copy(),  # read-only copy
            "llm_call": self._simple_llm_call,
        }

    def _simple_llm_call(self, prompt: str) -> str:
        """
        Simplified LLM call for use by Skills.
        Does not run the full ReAct loop — single-turn completion only.
        """
        try:
            resp = self.client.messages.create(
                model=MODEL,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}]
            )
            return self._extract_text(resp.content)
        except Exception as e:
            self.logger.log_error("simple_llm_call failed", e)
            return ""

    def _confirm_dangerous(self, prompt_text: str) -> bool:
        """Safety confirmation callback; returns True if the user agrees to proceed."""
        try:
            answer = input(prompt_text).strip().lower()
            return answer in {"y", "yes"}
        except (EOFError, KeyboardInterrupt):
            return False

    def _format_skill_list(self) -> str:
        """Format the Skill list for injection into the system prompt."""
        manifests = get_skill_manifests()
        if not manifests:
            return "  (none)"
        lines = []
        for m in manifests:
            lines.append(f"  /{m['name']}: {m['description']}")
            lines.append(f"    Usage: {m['usage']}")
        return "\n".join(lines)

    @staticmethod
    def _extract_text(content_blocks) -> str:
        """Extract plain text from a list of content blocks."""
        parts = []
        for block in content_blocks:
            if hasattr(block, "text"):
                parts.append(block.text)
        return "\n".join(parts).strip()

    @staticmethod
    def _summarize_content(content_blocks) -> str:
        """Generate a short summary of content blocks for logging."""
        parts = []
        for block in content_blocks:
            if block.type == "text":
                parts.append(f"text({len(block.text)}chars)")
            elif block.type == "tool_use":
                parts.append(f"tool_use({block.name})")
        return " + ".join(parts) if parts else "empty"