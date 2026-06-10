from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, TYPE_CHECKING
from pydantic import BaseModel

class ToolResult(BaseModel):
    """Unified tool return format"""
    success: bool
    output: str          # result on success, error message on failure
    is_dangerous: bool = False   # flag indicating user confirmation is required

class BaseTool(ABC):
    name: str            # unique name used when the LLM calls this tool
    description: str     # tells the LLM what this tool does
    
    @abstractmethod
    def get_schema(self) -> dict:
        """Return the JSON schema in Anthropic tool_use format"""
        pass

    @abstractmethod
    def execute(self, **kwargs) -> ToolResult:
        """Execute the tool logic"""
        pass

    def to_anthropic_tool(self) -> dict:
        """Convert to the format required by the Anthropic API, passed directly to client.messages.create()"""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.get_schema()
        }
    
@dataclass
class ToolCall:
    tool_name: str
    tool_input: dict
    reason: str = ""


@dataclass
class StepResult:
    tool_call: ToolCall
    tool_result: ToolResult 
    step_index: int = 0


@dataclass
class SkillResult:
    success: bool
    summary: str
    steps_completed: list[StepResult] = field(default_factory=list)
    artifacts: dict[str, Any] = field(default_factory=dict)
    error: str = ""