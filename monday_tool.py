"""
tools/monday_tool.py
Fetch case details from a Monday.com item by item ID.
"""

import os
import requests


MONDAY_API_URL = "https://api.monday.com/v2"


def get_case_details(item_id: str) -> dict:
    """
    Pull all column values for a Monday.com item (a legal case).
    Returns a dict with case fields or raises on error.
    """
    api_key = os.getenv("MONDAY_API_KEY")
    if not api_key:
        raise EnvironmentError("MONDAY_API_KEY is not set in environment.")

    query = """
    query ($itemId: [ID!]) {
      items(ids: $itemId) {
        id
        name
        column_values {
          id
          title
          text
          value
        }
        board {
          name
        }
      }
    }
    """

    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
    }

    response = requests.post(
        MONDAY_API_URL,
        json={"query": query, "variables": {"itemId": [item_id]}},
        headers=headers,
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()

    items = data.get("data", {}).get("items", [])
    if not items:
        raise ValueError(f"No Monday.com item found for ID: {item_id}")

    item = items[0]

    # Flatten column values into a readable dict
    columns = {col["title"]: col["text"] for col in item["column_values"]}

    return {
        "item_id": item["id"],
        "case_name": item["name"],
        "board": item["board"]["name"],
        **columns,
    }


def update_item_status(item_id: str, column_id: str, status_label: str) -> bool:
    """
    Optional: update a column value on a Monday.com item.
    Useful for marking 'Client Notified' after sending the email.
    """
    api_key = os.getenv("MONDAY_API_KEY")
    board_id = os.getenv("MONDAY_BOARD_ID")

    mutation = """
    mutation ($boardId: ID!, $itemId: ID!, $columnId: String!, $value: JSON!) {
      change_simple_column_value(
        board_id: $boardId,
        item_id: $itemId,
        column_id: $columnId,
        value: $value
      ) {
        id
      }
    }
    """

    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
    }

    response = requests.post(
        MONDAY_API_URL,
        json={
            "query": mutation,
            "variables": {
                "boardId": board_id,
                "itemId": item_id,
                "columnId": column_id,
                "value": status_label,
            },
        },
        headers=headers,
        timeout=15,
    )
    response.raise_for_status()
    return True
