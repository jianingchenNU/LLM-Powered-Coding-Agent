# skills/test_skill.py

import os
from typing import Generator
from skills.base_skill import BaseSkill
from tools.base import ToolCall, StepResult, SkillResult

# Test framework detection rules, ordered by priority
# (detection file/marker, run command, framework name)
FRAMEWORK_DETECTORS = [
    ("pytest.ini",        "pytest -v --tb=short 2>&1",        "pytest"),
    ("pyproject.toml",    "pytest -v --tb=short 2>&1",        "pytest"),
    ("setup.cfg",         "pytest -v --tb=short 2>&1",        "pytest"),
    ("package.json",      "npm test -- --passWithNoTests",     "jest/npm"),
    ("Makefile",          "make test",                         "make"),
    ("requirements.txt",  "python -m pytest -v --tb=short 2>&1", "pytest (fallback)"),
]

class TestSkill(BaseSkill):
    name = "test"
    description = "Auto-detect the test framework, run the test suite, and return a structured summary of failures."
    usage = "/test [optional: path or test name filter]"

    def run(self, args: str, context: dict) -> Generator[ToolCall, StepResult, SkillResult]:
        workspace = context.get("workspace", ".")
        llm_call  = context.get("llm_call")

        # Step 1: detect test framework
        step1 = yield ToolCall(
            tool_name="shell_execute",
            tool_input={"command": "ls -1", "working_dir": workspace},
            reason="List workspace files to detect test framework"
        )

        run_cmd, framework = self._detect_framework(
            step1.tool_result.output if step1.tool_result.success else "",
            workspace
        )

        # If the user passed a filter argument (e.g., a specific test file or function name)
        if args.strip() and "pytest" in run_cmd:
            run_cmd = f"pytest -v --tb=short {args.strip()} 2>&1"

        # Step 2: run tests
        step2 = yield ToolCall(
            tool_name="shell_execute",
            tool_input={
                "command": run_cmd,
                "working_dir": workspace,
                "timeout": 120   # tests can take a while; use a generous timeout
            },
            reason=f"Run test suite using {framework}"
        )

        raw_output = step2.tool_result.output
        steps = [step1, step2]

        # ── Step 3: parse results + optional LLM summary ────────────
        passed, failed, errors = self._parse_pytest_output(raw_output)
        all_passed = (failed == 0 and errors == 0)

        if all_passed:
            summary = f"All tests passed ({passed} passed) using {framework}."
        else:
            summary = (
                f"Test run failed using {framework}.\n"
                f"Passed: {passed} | Failed: {failed} | Errors: {errors}\n\n"
            )
            # If LLM is available, use it to analyze failure reasons
            if llm_call and not all_passed:
                truncated = raw_output[-3000:]  # take the tail; failure info is usually at the end
                analysis = llm_call(
                    "Analyze the following test output and briefly explain "
                    "the root cause of each failure in plain English.\n\n"
                    f"Test output:\n{truncated}"
                )
                summary += f"Failure analysis:\n{analysis}"

        return SkillResult(
            success=all_passed,
            summary=summary,
            steps_completed=steps,
            artifacts={
                "framework": framework,
                "raw_output": raw_output,
                "passed": passed,
                "failed": failed,
                "errors": errors,
            }
        )

    def _detect_framework(self, ls_output: str, workspace: str) -> tuple[str, str]:
        """Detect the test framework from workspace files and return (run_command, framework_name)."""
        files_in_ws = set(ls_output.splitlines())
        for marker, cmd, name in FRAMEWORK_DETECTORS:
            if marker in files_in_ws or os.path.exists(os.path.join(workspace, marker)):
                return cmd, name
        # Final fallback
        return "python -m pytest -v 2>&1", "pytest (default)"

    def _parse_pytest_output(self, output: str) -> tuple[int, int, int]:
        """Extract the passed/failed/error counts from pytest output."""
        passed = failed = errors = 0
        for line in output.splitlines():
            # Match summary lines like "5 passed, 2 failed, 1 error"
            if "passed" in line or "failed" in line or "error" in line:
                import re
                p = re.search(r"(\d+) passed", line)
                f = re.search(r"(\d+) failed", line)
                e = re.search(r"(\d+) error", line)
                if p: passed = int(p.group(1))
                if f: failed = int(f.group(1))
                if e: errors = int(e.group(1))
        return passed, failed, errors