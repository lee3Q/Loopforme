"""A node can return its result or ask the current coding-agent session for one."""
from dataclasses import dataclass


@dataclass
class SessionJob:
    instruction: str
    material: dict
