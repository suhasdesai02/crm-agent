"""
mock_crm.py — an in-memory, fake CRM system.

This simulates the kind of internal API a real agent would call (a CRM,
a ticketing system, an ERP). It's deliberately simple and stateful only
for the current process (no real database) — the point of this project
is the *agent loop* around tool use, not building a real CRM.
"""

import itertools

_contact_id_counter = itertools.count(1)
_deal_id_counter = itertools.count(1)

# In-memory "database"
_contacts = {}  # id -> {id, name, company, email}
_deals = {}     # id -> {id, contact_id, company, amount, stage}


def reset():
    """Clear all data — used between test runs / demo resets."""
    global _contacts, _deals
    _contacts = {}
    _deals = {}


def create_contact(name: str, company: str, email: str) -> dict:
    contact_id = next(_contact_id_counter)
    contact = {"id": contact_id, "name": name, "company": company, "email": email}
    _contacts[contact_id] = contact
    return contact


def search_contacts(query: str) -> list[dict]:
    """Case-insensitive search across name and company."""
    query_lower = query.lower()
    return [
        c for c in _contacts.values()
        if query_lower in c["name"].lower() or query_lower in c["company"].lower()
    ]


def create_deal(contact_id: int, company: str, amount: float, stage: str) -> dict:
    if contact_id not in _contacts:
        raise ValueError(f"No contact with id {contact_id}")
    deal_id = next(_deal_id_counter)
    deal = {
        "id": deal_id,
        "contact_id": contact_id,
        "company": company,
        "amount": amount,
        "stage": stage,
    }
    _deals[deal_id] = deal
    return deal


def get_deals(company: str) -> list[dict]:
    """Return all deals associated with a company name (case-insensitive)."""
    company_lower = company.lower()
    return [d for d in _deals.values() if d["company"].lower() == company_lower]
