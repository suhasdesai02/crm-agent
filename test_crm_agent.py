"""
Tests for mock_crm.py and the execute_tool dispatcher in crm_agent.py.

The actual agent loop (run_agent) makes live API calls and is verified by
running the tool manually, not here — same pattern as Projects 1 and 2.
"""

import pytest

import mock_crm
from crm_agent import execute_tool


@pytest.fixture(autouse=True)
def reset_crm():
    """Ensure each test starts with a clean, empty CRM."""
    mock_crm.reset()
    yield
    mock_crm.reset()


# ---------- mock_crm ----------

def test_create_contact_assigns_incrementing_ids():
    c1 = mock_crm.create_contact("Alice", "Acme", "alice@acme.com")
    c2 = mock_crm.create_contact("Bob", "Acme", "bob@acme.com")
    assert c1["id"] != c2["id"]


def test_search_contacts_matches_name_case_insensitive():
    mock_crm.create_contact("Jane Doe", "Acme Corp", "jane@acme.com")
    results = mock_crm.search_contacts("jane")
    assert len(results) == 1
    assert results[0]["name"] == "Jane Doe"


def test_search_contacts_matches_company():
    mock_crm.create_contact("Jane Doe", "Acme Corp", "jane@acme.com")
    results = mock_crm.search_contacts("acme")
    assert len(results) == 1


def test_search_contacts_no_match_returns_empty():
    mock_crm.create_contact("Jane Doe", "Acme Corp", "jane@acme.com")
    assert mock_crm.search_contacts("nonexistent") == []


def test_create_deal_links_to_existing_contact():
    contact = mock_crm.create_contact("Jane Doe", "Acme Corp", "jane@acme.com")
    deal = mock_crm.create_deal(contact["id"], "Acme Corp", 50000, "proposal")
    assert deal["contact_id"] == contact["id"]
    assert deal["amount"] == 50000


def test_create_deal_unknown_contact_raises():
    with pytest.raises(ValueError, match="No contact"):
        mock_crm.create_deal(999, "Acme Corp", 50000, "proposal")


def test_get_deals_filters_by_company():
    contact = mock_crm.create_contact("Jane Doe", "Acme Corp", "jane@acme.com")
    mock_crm.create_deal(contact["id"], "Acme Corp", 50000, "proposal")
    mock_crm.create_deal(contact["id"], "Other Co", 10000, "prospecting")

    acme_deals = mock_crm.get_deals("Acme Corp")
    assert len(acme_deals) == 1
    assert acme_deals[0]["company"] == "Acme Corp"


def test_get_deals_no_deals_returns_empty():
    assert mock_crm.get_deals("Nobody Inc") == []


# ---------- execute_tool dispatcher ----------

def test_execute_tool_create_contact_success():
    result, is_error = execute_tool("create_contact", {"name": "Jane", "company": "Acme", "email": "j@acme.com"})
    assert is_error is False
    assert result["name"] == "Jane"


def test_execute_tool_unknown_tool_returns_error():
    result, is_error = execute_tool("delete_everything", {})
    assert is_error is True
    assert "Unknown tool" in result["error"]


def test_execute_tool_invalid_args_returns_error_not_exception():
    # create_deal for a contact_id that doesn't exist should be caught and
    # returned as an error dict, not raise an uncaught exception — this is
    # what lets the agent loop recover instead of crashing.
    result, is_error = execute_tool("create_deal", {
        "contact_id": 999, "company": "Acme", "amount": 100, "stage": "proposal"
    })
    assert is_error is True
    assert "error" in result


def test_execute_tool_missing_required_arg_returns_error_not_exception():
    # Missing a required kwarg should be caught (TypeError) and returned
    # as an error dict, matching how a real malformed tool call would be handled.
    result, is_error = execute_tool("create_contact", {"name": "Jane"})
    assert is_error is True
