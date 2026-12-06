from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    # Set by the agent on every turn, so a reply can be traced to what produced it.
    model: str | None
    # None when the prompt came from the local fallback text rather than the registry.
    prompt_version: int | None
