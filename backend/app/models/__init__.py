"""ORM models for persistent TrustDesk entities.

Importing this package registers every model on the shared declarative Base.
No tables are created on import.
"""

from app.models.agent_run_trace import AgentRunTrace
from app.models.approval import Approval
from app.models.base import Base, utcnow
from app.models.customer import Customer
from app.models.draft_reply import DraftReply
from app.models.eval_run import EvalRun
from app.models.feedback import Feedback
from app.models.knowledge_document import KnowledgeDocument
from app.models.order import Order
from app.models.ticket import Ticket
from app.models.tool_action import ToolAction

__all__ = [
    "AgentRunTrace",
    "Approval",
    "Base",
    "Customer",
    "DraftReply",
    "EvalRun",
    "Feedback",
    "KnowledgeDocument",
    "Order",
    "Ticket",
    "ToolAction",
    "utcnow",
]
