import subprocess
import shlex
from .base import BaseTool, ToolResult

# Explicitly listed dangerous command prefixes — simple but sufficient
DANGEROUS_PATTERNS = [
    "rm ", "rm\t", "rmdir", "del ", "format",
    "dd ", "mkfs", "shutdown", "reboot",
    "chmod 777", "> /dev/", ":(){ :|:& };:"
]

class ShellExecuteTool(BaseTool):
    name = "shell_execute"
    description = (
        "Execute a shell command in the workspace and return stdout and stderr. "
        "Use for running scripts, compiling code, running tests, git commands, etc. "
        "Commands that delete files or modify system settings require user confirmation."
    )

    def get_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute."
                },
                "working_dir": {
                    "type": "string",
                    "description": "Optional: directory to run the command in. Defaults to current directory."
                },
                "timeout": {
                    "type": "integer",
                    "description": "Optional: timeout in seconds (default 30)."
                }
            },
            "required": ["command"]
        }

    def _is_dangerous(self, command: str) -> bool:
        cmd_lower = command.lower().strip()
        return any(cmd_lower.startswith(p) or f" {p}" in cmd_lower
                   for p in DANGEROUS_PATTERNS)

    def execute(self, command: str, working_dir: str = None, timeout: int = 30, force: bool = False) -> ToolResult:
        
        dangerous = self._is_dangerous(command)

        # The dangerous flag is handled by the agent loop; return the flag here for confirmation
        if dangerous and not force:
            return ToolResult(
                success=False,
                output=f"[REQUIRES CONFIRMATION] Command flagged as potentially dangerous: `{command}`",
                is_dangerous=True
            )

        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=working_dir,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            output_parts = []
            if result.stdout:
                output_parts.append(f"[stdout]\n{result.stdout}")
            if result.stderr:
                output_parts.append(f"[stderr]\n{result.stderr}")
            output_parts.append(f"[exit code] {result.returncode}")

            return ToolResult(
                success=(result.returncode == 0),
                output="\n".join(output_parts) or "(no output)"
            )

        except subprocess.TimeoutExpired:
            return ToolResult(success=False, output=f"Error: Command timed out after {timeout}s")
        except Exception as e:
            return ToolResult(success=False, output=f"Error: {str(e)}")