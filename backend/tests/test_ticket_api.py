"""Tests for the ticket API routes and service.

Route functions are invoked directly with a test session because the project
does not ship an HTTP test client dependency (httpx/TestClient).

Run from the repository root:

    PYTHONPATH=backend .venv\\Scripts\\python -m unittest discover -s backend/tests -v
"""

import unittest
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.tickets import get_ticket as get_ticket_route
from app.api.tickets import list_tickets as list_tickets_route
from app.models import Base, Customer, Order, Ticket


def make_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


class TicketApiTestBase(unittest.TestCase):
    def setUp(self):
        self.session = make_session()
        customer = Customer(customer_id="cus_1", name="Asha", email="a@example.com", verified=True)
        order = Order(order_id="ord_1", customer=customer, status="delivered")
        self.session.add_all(
            [
                customer,
                order,
                Ticket(
                    ticket_id="tkt_1",
                    customer=customer,
                    order=order,
                    channel="email",
                    subject="Damaged item",
                    body="Left earbud cracked",
                    status="open",
                    category="refund",
                    priority="medium",
                    created_at=datetime(2026, 6, 28, tzinfo=timezone.utc),
                ),
                Ticket(
                    ticket_id="tkt_2",
                    customer=customer,
                    channel="chat",
                    subject="Where is my order",
                    body="No movement",
                    status="open",
                    category="shipping",
                    priority="high",
                    created_at=datetime(2026, 7, 2, tzinfo=timezone.utc),
                ),
                Ticket(
                    ticket_id="tkt_3",
                    customer=customer,
                    subject="Closed one",
                    body="Resolved",
                    status="closed",
                    category="general",
                    priority="low",
                    created_at=datetime(2026, 7, 5, tzinfo=timezone.utc),
                ),
            ]
        )
        self.session.commit()

    def tearDown(self):
        self.session.close()
        self.session.get_bind().dispose()


class TestListTickets(TicketApiTestBase):
    def test_returns_all_tickets(self):
        result = list_tickets_route(session=self.session)
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0].ticket_id, "tkt_1")

    def test_empty_when_no_match(self):
        result = list_tickets_route(session=self.session, category="nonexistent")
        self.assertEqual(result, [])

    def test_pagination(self):
        page1 = list_tickets_route(session=self.session, skip=0, limit=2)
        page2 = list_tickets_route(session=self.session, skip=2, limit=2)
        self.assertEqual([t.ticket_id for t in page1], ["tkt_1", "tkt_2"])
        self.assertEqual([t.ticket_id for t in page2], ["tkt_3"])

    def test_filters(self):
        by_category = list_tickets_route(session=self.session, category="shipping")
        self.assertEqual([t.ticket_id for t in by_category], ["tkt_2"])
        by_priority = list_tickets_route(session=self.session, priority="low")
        self.assertEqual([t.ticket_id for t in by_priority], ["tkt_3"])
        by_status = list_tickets_route(session=self.session, status="closed")
        self.assertEqual([t.ticket_id for t in by_status], ["tkt_3"])

    def test_includes_customer_and_order(self):
        result = list_tickets_route(session=self.session, category="refund")
        ticket = result[0]
        self.assertEqual(ticket.customer.name, "Asha")
        self.assertEqual(ticket.order.order_id, "ord_1")
        self.assertIsNone(
            list_tickets_route(session=self.session, category="shipping")[0].order
        )

    def test_response_excludes_eval_labels(self):
        ticket = list_tickets_route(session=self.session)[0]
        self.assertNotIn("expected_category", ticket.model_dump())
        self.assertNotIn("expected_actions", ticket.model_dump())


class TestGetTicket(TicketApiTestBase):
    def test_returns_ticket_with_context(self):
        ticket = get_ticket_route(ticket_id="tkt_1", session=self.session)
        self.assertEqual(ticket.ticket_id, "tkt_1")
        self.assertEqual(ticket.customer.customer_id, "cus_1")
        self.assertEqual(ticket.order.status, "delivered")

    def test_nullable_order(self):
        ticket = get_ticket_route(ticket_id="tkt_2", session=self.session)
        self.assertIsNone(ticket.order_id)
        self.assertIsNone(ticket.order)

    def test_missing_ticket_raises_404(self):
        with self.assertRaises(HTTPException) as ctx:
            get_ticket_route(ticket_id="tkt_missing", session=self.session)
        self.assertEqual(ctx.exception.status_code, 404)


class TestRouterRegistration(unittest.TestCase):
    def test_routes_registered(self):
        from app.main import app

        paths = set(app.openapi()["paths"])
        self.assertIn("/tickets", paths)
        self.assertIn("/tickets/{ticket_id}", paths)
        self.assertIn("/health", paths)
        self.assertIn("/database/health", paths)


if __name__ == "__main__":
    unittest.main()
