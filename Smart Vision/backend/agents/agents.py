"""The specialist agents.

Each agent owns one tool and knows when it is useful. The orchestrator asks agents
to run; agents call their tool and add their findings to the shared context.
"""

from __future__ import annotations

from backend.rag.retriever import has_telugu
from backend.tools.registry import TOOLS, Context, ToolResult, hazard_guidance_query


class Agent:
    name = "agent"
    tool = ""

    def run(self, ctx: Context) -> ToolResult:
        return TOOLS[self.tool](ctx)


class VisionAgent(Agent):
    """Runs the object detector on the image."""
    name = "Vision Agent"
    tool = "detect_objects"


class SceneUnderstandingAgent(Agent):
    """Turns detections into positions, an evidence-based description and hazard cues."""
    name = "Scene Understanding Agent"
    tool = "describe_scene"


class OCRAgent(Agent):
    """Reads printed text in the image."""
    name = "OCR Agent"
    tool = "read_text"


class AccessibilityRAGAgent(Agent):
    """Finds general guidance in the local knowledge base.

    It builds its own search query: from hazards found in the scene when there are any,
    otherwise from the user's question.
    """
    name = "Accessibility/RAG Agent"
    tool = "retrieve_guidance"

    def __init__(self, purpose: str = "question"):
        self.purpose = purpose

    def run(self, ctx: Context) -> ToolResult:
        if self.purpose == "hazards":
            # hazard words first, plus the user's own words (e.g. "can I cross here")
            # (a Telugu question is searched separately, so it is not mixed into English hazard words)
            extra = "" if has_telugu(ctx.query) else ctx.query
            ctx.results["guidance_query"] = f"{hazard_guidance_query(ctx)} {extra}".strip()
        elif self.purpose == "reading_tips":
            ctx.results["guidance_query"] = "text hard to read glare distance angle"
        else:
            ctx.results["guidance_query"] = ctx.query
        return super().run(ctx)
