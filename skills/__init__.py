from skills.commit_skill import CommitSkill
from skills.test_skill import TestSkill
from skills.base_skill import BaseSkill

# Register all Skills
# To add a new Skill, simply append it here — no changes to Agent Loop code needed
_SKILL_CLASSES = [
    CommitSkill,
    TestSkill,
    # Future: ReviewSkill, SetupSkill, ...
]

def get_skill_registry() -> dict[str, BaseSkill]:
    """
    Return a dict of name -> Skill instance.
    Used by Agent Loop to route /command inputs.
    """
    return {cls.name: cls() for cls in _SKILL_CLASSES}

def get_skill_manifests() -> list[dict]:
    """
    Return a list of metadata for all Skills, injectable into the system prompt
    so the LLM knows which skills are available.
    """
    return [cls.get_manifest() for cls in _SKILL_CLASSES]