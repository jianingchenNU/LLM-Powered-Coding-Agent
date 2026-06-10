# skills/base_skill.py

from abc import ABC, abstractmethod
from typing import Generator, TYPE_CHECKING
from tools.base import ToolCall, StepResult, SkillResult

if TYPE_CHECKING:
    from tools.base import BaseTool   # only imported during type checking to avoid circular imports

class BaseSkill(ABC):
    """
    Abstract base class for all Skills.

    Design philosophy:
      A Skill acts as a "director" — it knows what to do but does not act directly.
      It yields ToolCall to tell the Agent Loop which tool to execute next.
      After the Loop executes, it sends back a StepResult, and the Skill decides its next step.

      This generator protocol is the core contract between Skill and Loop:
        - Skill  yields  ToolCall    →  "I need to execute this"
        - Loop   sends   StepResult  →  "Here is the execution result"
        - Skill  returns SkillResult →  "I am done; here is the outcome"
    """

    # Metadata that subclasses must define
    name: str           # trigger name, e.g. "commit"; matched when the user inputs /commit
    description: str    # human-readable description shown to the user
    usage: str          # usage example, e.g. "/commit [optional message]"

    @abstractmethod
    def run(self, args: str, context: dict) -> Generator[ToolCall, StepResult, SkillResult]:
        """
        Main logic of the Skill, implemented as a generator function.

        Args:
            args:    parameters after the slash command, e.g. "fix login bug" from "/commit fix login bug"
            context: runtime context injected by the Agent Loop, containing:
                     - "workspace": str, the current working directory
                     - "conversation_history": list, conversation history (read-only)
                     - "llm_call": Callable, available if the Skill needs LLM-generated content (e.g. commit message)

        Yields:
            ToolCall: requests the Loop to execute a tool call

        Receives (via generator.send()):
            StepResult: the result after the Loop executes the tool

        Returns:
            SkillResult: the final result of the entire Skill
        """
        ...

    @classmethod
    def get_manifest(cls) -> dict:
        """
        Return a serializable Skill description for the Loop to display to the LLM or user.
        Subclasses do not need to override this; it is auto-generated from class attributes.
        """
        return {
            "name": cls.name,
            "description": cls.description,
            "usage": cls.usage,
        }