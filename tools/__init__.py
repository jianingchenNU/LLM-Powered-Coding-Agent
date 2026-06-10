from tools.file_read import FileReadTool
from tools.file_write import FileWriteTool
from tools.shell_execute import ShellExecuteTool
from tools.search import SearchTool
from tools.base import BaseTool

def get_all_tools() -> list[BaseTool]:
    return [
        FileReadTool(),
        FileWriteTool(),
        ShellExecuteTool(),
        SearchTool(),
    ]

def get_tool_registry() -> dict[str, BaseTool]:
    return {tool.name: tool for tool in get_all_tools()}