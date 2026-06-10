"""
Interface protocol between Agent Loop and Skill System.
Only defines the interface; loop.py must adhere to this contract when implementing.
"""

from tools.base import ToolCall, StepResult, SkillResult, ToolResult
from skills.base_skill import BaseSkill
from typing import Callable

def execute_skill(
    skill: BaseSkill,
    args: str,
    context: dict,
    tool_registry: dict,
    confirm_dangerous: Callable[[str], bool],
) -> SkillResult:
    """
    Standard way for the Loop to invoke a Skill.
    This function drives the Skill generator protocol.

    Args:
        skill:             the Skill instance to execute
        args:              parameter string from user input
        context:           context injected into the Skill (includes llm_call, workspace, etc.)
        tool_registry:     name -> BaseTool mapping from get_tool_registry()
        confirm_dangerous: callback to ask the user to confirm a dangerous operation
    """
    gen = skill.run(args, context)
    step_result = None
    step_index = 0

    try:
        while True:
            # Drive the generator: first call uses next(), subsequent calls use send(step_result)
            tool_call: ToolCall = gen.send(step_result)

            # Look up tool
            tool = tool_registry.get(tool_call.tool_name)
            if tool is None:
                tool_result = ToolResult(
                    success=False,
                    output=f"Error: Tool '{tool_call.tool_name}' not found in registry."
                )
            else:
                # Trial run to check if the operation is dangerous
                tool_result = tool.execute(**tool_call.tool_input)

                # Safety layer: dangerous operations require user confirmation
                if tool_result.is_dangerous:
                    confirmed = confirm_dangerous(
                        f"[Skill: {skill.name}] Step {step_index + 1}\n"
                        f"Tool: {tool_call.tool_name}\n"
                        f"Input: {tool_call.tool_input}\n"
                        f"Reason: {tool_call.reason}\n"
                        "Proceed? (y/n): "
                    )
                    if not confirmed:
                        return SkillResult(
                            success=False,
                            summary=f"Skill '{skill.name}' aborted by user at step {step_index + 1}.",
                            error="User declined dangerous action."
                        )
                    # Re-execute after user confirmation (shell_execute will no longer intercept at this point)
                    # Note: ShellExecuteTool must support force=True to bypass the dangerous check
                    tool_result = tool.execute(**tool_call.tool_input, force=True)

            step_result = StepResult(
                tool_call=tool_call,
                tool_result=tool_result,
                step_index=step_index
            )
            step_index += 1

    except StopIteration as e:
        # The generator return value is captured here
        return e.value