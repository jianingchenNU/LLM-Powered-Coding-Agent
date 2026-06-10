import os
import re
import fnmatch
from .base import BaseTool, ToolResult

class SearchTool(BaseTool):
    name = "search"
    description = (
        "Search for files by name pattern, or search file contents by keyword/regex. "
        "Use find_files mode to locate files, use grep_content mode to find where a "
        "specific string or pattern appears inside files."
    )

    def get_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": ["find_files", "grep_content"],
                    "description": "'find_files': search by filename pattern. 'grep_content': search inside file contents."
                },
                "pattern": {
                    "type": "string",
                    "description": "For find_files: glob pattern like '*.py'. For grep_content: keyword or regex."
                },
                "directory": {
                    "type": "string",
                    "description": "Root directory to search in. Defaults to current directory."
                },
                "file_pattern": {
                    "type": "string",
                    "description": "For grep_content: only search inside files matching this glob (e.g. '*.py')."
                },
                "max_results": {
                    "type": "integer",
                    "description": "Max number of results to return (default 50)."
                }
            },
            "required": ["mode", "pattern"]
        }

    def execute(self, mode: str, pattern: str, directory: str = ".",
                file_pattern: str = "*", max_results: int = 50) -> ToolResult:
        try:
            if mode == "find_files":
                return self._find_files(pattern, directory, max_results)
            elif mode == "grep_content":
                return self._grep_content(pattern, directory, file_pattern, max_results)
            else:
                return ToolResult(success=False, output=f"Error: Unknown mode '{mode}'")
        except Exception as e:
            return ToolResult(success=False, output=f"Error: {str(e)}")

    def _find_files(self, pattern: str, directory: str, max_results: int) -> ToolResult:
        matches = []
        for root, dirs, files in os.walk(directory):
            dirs[:] = [d for d in dirs if d not in {'.git', '__pycache__', 'node_modules', '.venv', 'logs'}]
            for fname in files:
                if fnmatch.fnmatch(fname, pattern):
                    matches.append(os.path.join(root, fname))
                    if len(matches) >= max_results:
                        break

        if not matches:
            return ToolResult(success=True, output=f"No files found matching '{pattern}' in {directory}")
        return ToolResult(success=True, output="\n".join(matches) + f"\n\n({len(matches)} files found)")

    def _grep_content(self, pattern: str, directory: str,
                      file_pattern: str, max_results: int) -> ToolResult:
        results = []
        try:
            regex = re.compile(pattern)
        except re.error:
            regex = re.compile(re.escape(pattern))  # fallback to literal matching

        for root, dirs, files in os.walk(directory):
            dirs[:] = [d for d in dirs if d not in {'.git', '__pycache__', 'node_modules', '.venv'}]
            for fname in files:
                if not fnmatch.fnmatch(fname, file_pattern):
                    continue
                fpath = os.path.join(root, fname)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        for lineno, line in enumerate(f, 1):
                            if regex.search(line):
                                results.append(f"{fpath}:{lineno}: {line.rstrip()}")
                                if len(results) >= max_results:
                                    break
                except Exception:
                    continue
            if len(results) >= max_results:
                break

        if not results:
            return ToolResult(success=True, output=f"No matches found for '{pattern}'")
        return ToolResult(success=True, output="\n".join(results) + f"\n\n({len(results)} matches)")