# tools/file_write.py
from __future__ import annotations

import os
from tools.base import BaseTool, ToolResult


class FileWriteTool(BaseTool):
    name = "file_write"
    description = (
        "Create a new file or overwrite an existing file with the given content. "
        "Can also apply a targeted edit by replacing a specific string in the file. "
        "WARNING: Overwriting existing files is irreversible."
    )

    def get_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to create or modify."
                },
                "content": {
                    "type": "string",
                    "description": "Full content to write to the file."
                },
                "old_str": {
                    "type": "string",
                    "description": "Exact string to find in the file for targeted replacement."
                },
                "new_str": {
                    "type": "string",
                    "description": "String to replace old_str with."
                }
            },
            "required": ["path"]
        }

    def execute(self, path: str, content: str = None,
                old_str: str = None, new_str: str = None,
                force: bool = False) -> ToolResult:
        try:
            # Mode 1: str_replace precise edit
            if old_str is not None:
                # Do not execute before confirmation; return the dangerous flag directly
                if not force:
                    return ToolResult(
                        success=False,
                        output=f"Pending edit to {path}",
                        is_dangerous=True
                    )
                # Only execute when force=True
                if not os.path.exists(path):
                    return ToolResult(success=False, output=f"Error: File not found: {path}")
                with open(path, "r", encoding="utf-8") as f:
                    original = f.read()
                # Try exact match first; if it fails, retry after stripping trailing whitespace
                if old_str not in original:
                    stripped_original = "\n".join(line.rstrip() for line in original.splitlines())
                    stripped_old = "\n".join(line.rstrip() for line in old_str.splitlines())
                    if stripped_old in stripped_original:
                        original = stripped_original
                        old_str = stripped_old
                    else:
                        return ToolResult(success=False,
                                          output="Error: old_str not found in file. No changes made.")
                count = original.count(old_str)
                if count > 1:
                    return ToolResult(success=False,
                                      output=f"Error: old_str appears {count} times. Be more specific.")
                updated = original.replace(old_str, new_str or "", 1)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(updated)
                return ToolResult(success=True, output=f"Edit applied successfully to {path}")

            # Mode 2: full file overwrite
            elif content is not None:
                is_overwrite = os.path.exists(path)
                # Overwriting an existing file requires confirmation
                if is_overwrite and not force:
                    return ToolResult(
                        success=False,
                        output=f"Pending overwrite of {path}",
                        is_dangerous=True
                    )
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                action = "Overwrote" if is_overwrite else "Created"
                return ToolResult(
                    success=True,
                    output=f"{action} {path} ({len(content.splitlines())} lines)"
                )

            else:
                return ToolResult(success=False,
                                  output="Error: Must provide either 'content' or 'old_str'.")

        except PermissionError:
            return ToolResult(success=False, output=f"Error: Permission denied: {path}")
        except Exception as e:
            return ToolResult(success=False, output=f"Error: {str(e)}")