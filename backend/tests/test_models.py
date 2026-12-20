"""Verification tests for the SQLAlchemy models.

Run from the repository root:

    .venv\\Scripts\\python -m unittest discover -s backend/tests -v

or with pytest once it is installed:

    .venv\\Scripts\\python -m pytest backend/tests
"""

import unittest

from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AgentRunTrace,
    Approval,
    Base,
    Customer,
    DraftReply,
    EvalRun,
    Feedback,
    KnowledgeDocument,
    Order,
    Ticket,
    ToolAction,
)

EXPECTED_TABLES = {
    "customers",
    "orders",
    "tickets",
    "knowledge_documents",
    "draft_replies",
    "tool_actions",
    "approvals",
    "agent_run_traces",
    "eval_runs",
    "feedback",
}


def make_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


class TestModelMetadata(unittest.TestCase):
    def test_all_ten_models_registered(self):
        self.assertEqual(set(Base.metadata.tables), EXPECTED_TABLES)

    def test_foreign_keys_present(self):
        fks = {
            (table_name, tuple(sorted({fk.column.table.name for fk in table.foreign_keys})))
            for table_name, table in Base.metadata.tables.items()
            if table.foreign_keys
        }
        expected = {
            ("orders", ("customers",)),
            ("tickets", ("customers", "orders")),
            ("draft_replies", ("tickets",)),
            ("tool_actions", ("tickets",)),
            ("approvals", ("draft_replies", "tool_actions")),
            ("agent_run_traces", ("tickets",)),
            ("feedback", ("draft_replies", "tickets")),
        }
        self.assertEqual(fks, expected)

    def test_ticket_order_id_nullable(self):
        column = Base.metadata.tables["tickets"].columns["order_id"]
        self.assertTrue(column.nullable)

    def test_tool_action_idempotency_unique(self):
        constraints = Base.metadata.tables["tool_actions"].constraints
        unique_cols = {
            tuple(c.name for c in con.columns)
            for con in constraints
            if con.__class__.__name__ == "UniqueConstraint"
        }
        self.assertIn(("idempotency_key",), unique_cols)


class TestPersistence(unittest.TestCase):
    def setUp(self):
        self.session = make_session()

    def tearDown(self):
        self.session.close()
        self.session.get_bind().dispose()

    def _seed_graph(self):
        customer = Customer(customer_id="cus_1", name="A", email="a@example.com")
        order = Order(order_id="ord_1", customer=customer, status="delivered")
        ticket = Ticket(
            ticket_id="tkt_1",
            customer=customer,
            order=order,
            subject="Help",
            body="Body",
            category="refund",
            priority="medium",
        )
        ticket_no_order = Ticket(
            ticket_id="tkt_2", customer=customer, subject="Hi", body="No order"
        )
        self.session.add_all([customer, order, ticket, ticket_no_order])
        self.session.flush()
        return customer, order, ticket, ticket_no_order

    def test_insert_and_query(self):
        _, order, ticket, ticket_no_order = self._seed_graph()
        draft = DraftReply(draft_id="d1", ticket=ticket, body="Sorry!", citations=["KB-REFUND-001"])
        action = ToolAction(
            action_id="a1",
            ticket=ticket,
            tool_name="create_replacement_order",
            payload={"order_id": "ord_1"},
            risk_level="medium",
            requires_human_approval=True,
            idempotency_key="tkt_1-replacement-1",
        )
        approval = Approval(
            approval_id="ap1", tool_action=action, reviewer_id="mgr_1", decision="approved"
        )
        run = AgentRunTrace(
            run_id="r1", ticket=ticket, run_type="draft_reply", status="completed",
            retrieved_doc_ids=["KB-REFUND-001"],
        )
        kb = KnowledgeDocument(doc_id="KB-REFUND-001", title="Refund", content="...")
        feedback = Feedback(feedback_id="f1", ticket=ticket_no_order, rating=5)
        self.session.add_all([draft, action, approval, run, kb, feedback])
        self.session.commit()

        loaded = self.session.scalar(select(Ticket).where(Ticket.ticket_id == "tkt_1"))
        self.assertEqual(loaded.order_id, order.order_id)
        self.assertEqual(loaded.draft_replies[0].citations, ["KB-REFUND-001"])
        self.assertIsNone(
            self.session.scalar(select(Ticket).where(Ticket.ticket_id == "tkt_2")).order_id
        )

    def test_idempotency_key_unique(self):
        _, _, ticket, _ = self._seed_graph()
        for action_id, key in (("a1", "k1"), ("a2", "k1")):
            self.session.add(
                ToolAction(
                    action_id=action_id,
                    ticket=ticket,
                    tool_name="t",
                    payload={},
                    risk_level="low",
                    idempotency_key=key,
                )
            )
        with self.assertRaises(IntegrityError):
            self.session.commit()

    def test_eval_run(self):
        run = EvalRun(eval_run_id="ev1", status="completed", total_cases=8,
                      metrics={"triage_accuracy": 0.875})
        self.session.add(run)
        self.session.commit()
        self.assertEqual(self.session.get(EvalRun, "ev1").metrics["triage_accuracy"], 0.875)


if __name__ == "__main__":
    unittest.main()
