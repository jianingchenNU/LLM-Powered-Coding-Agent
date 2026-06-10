from typing import Generator
from skills.base_skill import BaseSkill
from tools.base import ToolCall, StepResult, SkillResult

class CommitSkill(BaseSkill):
    name = "commit"
    description = "Stage all changed files, generate a commit message from the diff, and create a git commit."
    usage = "/commit [optional: custom message]"

    def run(self, args: str, context: dict) -> Generator[ToolCall, StepResult, SkillResult]:
        workspace = context.get("workspace", ".")
        llm_call  = context.get("llm_call")   # Callable[[str], str], injected by the Loop

        # Check for uncommitted changes
        step1 = yield ToolCall(
            tool_name="shell_execute",
            tool_input={"command": "git status --porcelain", "working_dir": workspace},
            reason="Check for uncommitted changes"
        )
        if not step1.tool_result.success or not step1.tool_result.output.strip():
            return SkillResult(
                success=False,
                summary="Nothing to commit. Working tree is clean.",
                steps_completed=[step1]
            )

        # Get diff to generate commit message
        step2 = yield ToolCall(
            tool_name="shell_execute",
            tool_input={"command": "git diff --cached HEAD; git diff", "working_dir": workspace},
            reason="Get diff to generate commit message"
        )

        # Generate commit message
        if args.strip():
            # User provided a message directly; skip LLM generation
            commit_msg = args.strip()
        elif llm_call:
            diff_text = step2.tool_result.output[:3000]  # truncate to avoid overflowing context
            prompt = (
                "Based on the following git diff, write a concise commit message "
                "following the Conventional Commits format (type: subject). "
                "Reply with ONLY the commit message, no explanation.\n\n"
                f"Diff:\n{diff_text}"
            )
            commit_msg = llm_call(prompt).strip()
        else:
            commit_msg = "chore: update files"

        # Stage all changes
        step4 = yield ToolCall(
            tool_name="shell_execute",
            tool_input={"command": "git add -A", "working_dir": workspace},
            reason="Stage all changes"
        )
        if not step4.tool_result.success:
            return SkillResult(
                success=False,
                summary=f"Failed to stage files: {step4.tool_result.output}",
                steps_completed=[step1, step2, step4]
            )

        # Execute commit
        safe_msg = commit_msg.replace('"', '\\"')
        step5 = yield ToolCall(
            tool_name="shell_execute",
            tool_input={"command": f'git commit -m "{safe_msg}"', "working_dir": workspace},
            reason="Create git commit"
        )

        steps = [step1, step2, step4, step5]

        if step5.tool_result.success:
            # Extract commit hash
            hash_line = next(
                (l for l in step5.tool_result.output.splitlines() if l.startswith("[")), ""
            )
            return SkillResult(
                success=True,
                summary=f"Committed: {commit_msg}\n{hash_line}",
                steps_completed=steps,
                artifacts={"commit_message": commit_msg}
            )
        else:
            return SkillResult(
                success=False,
                summary=f"Commit failed: {step5.tool_result.output}",
                steps_completed=steps,
                error=step5.tool_result.output
            )