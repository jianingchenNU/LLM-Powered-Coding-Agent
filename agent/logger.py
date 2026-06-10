# agent/logger.py

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

class AgentLogger:
    """
    Structured logger — one .jsonl file per session.
    Implements the project requirement to "log every LLM call and tool invocation."
    The loop calls this exclusively and never prints directly.
    """

    def __init__(self, log_dir: str = "logs", session_id: str = None):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        self.session_id = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_path = self.log_dir / f"session_{self.session_id}.jsonl"
        self._step = 0

    def _write(self, event_type: str, data: dict):
        record = {
            "ts": time.time(),
            "step": self._step,
            "type": event_type,
            **data
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._step += 1

    def log_user_input(self, text: str):
        self._write("user_input", {"text": text})
        print(f"\n{'='*60}")
        print(f"[User] {text}")

    def log_llm_request(self, messages: list, tools: list):
        self._write("llm_request", {
            "message_count": len(messages),
            "tool_count": len(tools)
        })
        print(f"\n[→ LLM] Sending {len(messages)} messages, {len(tools)} tools available")

    def log_llm_response(self, stop_reason: str, content_summary: str):
        self._write("llm_response", {
            "stop_reason": stop_reason,
            "summary": content_summary
        })
        print(f"[← LLM] stop_reason={stop_reason} | {content_summary}")

    def log_tool_call(self, tool_name: str, tool_input: dict, tool_use_id: str):
        self._write("tool_call", {
            "tool": tool_name,
            "input": tool_input,
            "id": tool_use_id
        })
        print(f"\n[Tool ▶] {tool_name}({json.dumps(tool_input, ensure_ascii=False)[:120]})")

    def log_tool_result(self, tool_name: str, success: bool,
                        output_preview: str, is_dangerous: bool = False):
        self._write("tool_result", {
            "tool": tool_name,
            "success": success,
            "preview": output_preview[:200],
            "is_dangerous": is_dangerous
        })
        status = "✅" if success else "❌"
        danger = " ⚠️ DANGEROUS" if is_dangerous else ""
        print(f"[Tool ◀] {status}{danger} {tool_name}: {output_preview[:100]}")

    def log_skill_call(self, skill_name: str, args: str):
        self._write("skill_call", {"skill": skill_name, "args": args})
        print(f"\n[Skill ▶] /{skill_name} {args}")

    def log_skill_result(self, skill_name: str, success: bool, summary: str):
        self._write("skill_result", {"skill": skill_name, "success": success, "summary": summary})
        status = "✅" if success else "❌"
        print(f"[Skill ◀] {status} {skill_name}: {summary[:150]}")

    def log_safety_prompt(self, tool_name: str, tool_input: dict):
        self._write("safety_prompt", {"tool": tool_name, "input": tool_input})

    def log_error(self, msg: str, exc: Exception = None):
        self._write("error", {"msg": msg, "exc": str(exc) if exc else None})
        print(f"[ERROR] {msg}" + (f": {exc}" if exc else ""))

    def log_assistant_message(self, text: str):
        self._write("assistant_message", {"text": text[:500]})
        print(f"\n[Agent] {text}")