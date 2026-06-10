import os
from .base import BaseTool, ToolResult

class FileReadTool(BaseTool):
    name = "file_read"
    description = (
        "Read the contents of a file at the given path. "
        "Returns the file content as a string. "
        "Use this to inspect source code, configs, or any text file."
    )

    def get_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute or relative path to the file to read."
                },
                "start_line": {
                    "type": "integer",
                    "description": "Optional: first line to read (1-indexed). Useful for large files."
                },
                "end_line": {
                    "type": "integer",
                    "description": "Optional: last line to read (inclusive)."
                }
            },
            "required": ["path"]
        }

    def execute(self, path: str, start_line: int = None, end_line: int = None) -> ToolResult:
        try:
            if not os.path.exists(path):
                return ToolResult(success=False, output=f"Error: File not found: {path}")
            if not os.path.isfile(path):
                return ToolResult(success=False, output=f"Error: Path is a directory, not a file: {path}")

            with open(path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()

            # Handle line range
            if start_line is not None or end_line is not None:
                s = (start_line - 1) if start_line else 0
                e = end_line if end_line else len(lines)
                lines = lines[s:e]
                content = "".join(lines)
                note = f"[Lines {start_line or 1}-{end_line or len(lines)}]\n"
            else:
                content = "".join(lines)
                note = ""

            return ToolResult(success=True, output=note + content)

        except PermissionError:
            return ToolResult(success=False, output=f"Error: Permission denied: {path}")
        except Exception as e:
            return ToolResult(success=False, output=f"Error: {str(e)}")