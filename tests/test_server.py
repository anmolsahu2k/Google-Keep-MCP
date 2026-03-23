import json
import os
from unittest.mock import AsyncMock, patch

import pytest

from keep_mcp import keep_client, server

# --- Validation Tests ---


@pytest.mark.asyncio
async def test_create_note_title_too_long():
    result = await server.create_note(title="x" * 1001, text="body")
    data = json.loads(result)
    assert "error" in data
    assert "title" in data["error"].lower()
    assert "maximum length" in data["error"].lower()


@pytest.mark.asyncio
async def test_create_note_text_too_long():
    result = await server.create_note(title="ok", text="x" * 50001)
    data = json.loads(result)
    assert "error" in data
    assert "text" in data["error"].lower()


@pytest.mark.asyncio
async def test_create_list_too_many_items():
    items = [f"item-{i}" for i in range(501)]
    result = await server.create_list(title="ok", items=items)
    data = json.loads(result)
    assert "error" in data
    assert "too many items" in data["error"].lower()


@pytest.mark.asyncio
async def test_create_list_item_text_too_long():
    items = ["x" * 1001]
    result = await server.create_list(title="ok", items=items)
    data = json.loads(result)
    assert "error" in data
    assert "item text" in data["error"].lower()


@pytest.mark.asyncio
async def test_create_label_name_too_long():
    result = await server.create_label(name="x" * 101)
    data = json.loads(result)
    assert "error" in data
    assert "label name" in data["error"].lower()


@pytest.mark.asyncio
async def test_find_query_too_long():
    result = await server.find(query="x" * 501)
    data = json.loads(result)
    assert "error" in data
    assert "query" in data["error"].lower()


# --- Safety Enforcement Tests ---


@pytest.mark.asyncio
async def test_delete_note_requires_unsafe_mode():
    with patch.dict(os.environ, {"UNSAFE_MODE": ""}, clear=False):
        result = await server.delete_note(note_id="note-1")
    data = json.loads(result)
    assert "error" in data
    assert "UNSAFE_MODE" in data["error"]


@pytest.mark.asyncio
async def test_delete_label_requires_unsafe_mode():
    with patch.dict(os.environ, {"UNSAFE_MODE": ""}, clear=False):
        result = await server.delete_label(label_id="lbl-1")
    data = json.loads(result)
    assert "error" in data
    assert "UNSAFE_MODE" in data["error"]


@pytest.mark.asyncio
async def test_update_note_blocked_without_label():
    with patch.object(keep_client, "update_note", new_callable=AsyncMock) as mock_update:
        mock_update.side_effect = PermissionError(
            "Note does not have 'keep-mcp' label. Add the label or set UNSAFE_MODE=true."
        )
        result = await server.update_note(note_id="note-1", title="new title")
    data = json.loads(result)
    assert "error" in data
    assert "keep-mcp" in data["error"]


# --- Error Mapping Tests ---


@pytest.mark.asyncio
async def test_get_note_not_found():
    with patch.object(keep_client, "get_note", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = ValueError("Note with ID 'bad-id' not found.")
        result = await server.get_note(note_id="bad-id")
    data = json.loads(result)
    assert "error" in data
    assert "not found" in data["error"].lower()


@pytest.mark.asyncio
async def test_restore_note_not_found():
    with patch.object(keep_client, "restore_note", new_callable=AsyncMock) as mock_restore:
        mock_restore.side_effect = ValueError("Note with ID 'gone-id' not found.")
        result = await server.restore_note(note_id="gone-id")
    data = json.loads(result)
    assert "error" in data
    assert "not found" in data["error"].lower()


@pytest.mark.asyncio
async def test_find_auth_failure():
    with patch.object(keep_client, "find_notes", new_callable=AsyncMock) as mock_find:
        mock_find.side_effect = RuntimeError(
            "Failed to authenticate with Google Keep. Check GOOGLE_EMAIL and GOOGLE_MASTER_TOKEN."
        )
        result = await server.find()
    data = json.loads(result)
    assert "error" in data
    assert "authenticate" in data["error"].lower()


@pytest.mark.asyncio
async def test_create_note_sync_failure():
    with patch.object(keep_client, "create_note", new_callable=AsyncMock) as mock_create:
        mock_create.side_effect = RuntimeError(
            "Failed to sync with Google Keep. Check your network connection."
        )
        result = await server.create_note(title="Test", text="body")
    data = json.loads(result)
    assert "error" in data
    assert "sync" in data["error"].lower()
