"""Integration smoke tests against a real Google Keep account.

These tests are skipped unless GOOGLE_EMAIL and GOOGLE_MASTER_TOKEN are set.
They run with UNSAFE_MODE=true for cleanup and permanent delete testing.

WARNING: These tests create and delete real notes in your Google Keep account.
All test notes use a 'keep-mcp-test' prefix for isolation.
"""

import os

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("GOOGLE_EMAIL") or not os.environ.get("GOOGLE_MASTER_TOKEN"),
    reason="Requires GOOGLE_EMAIL and GOOGLE_MASTER_TOKEN environment variables",
)

# Track IDs for cleanup
_created_note_ids: list[str] = []
_created_label_ids: list[str] = []


@pytest.fixture(autouse=True)
def _enable_unsafe_mode():
    """Enable UNSAFE_MODE for smoke tests."""
    original = os.environ.get("UNSAFE_MODE")
    os.environ["UNSAFE_MODE"] = "true"
    yield
    if original is None:
        os.environ.pop("UNSAFE_MODE", None)
    else:
        os.environ["UNSAFE_MODE"] = original


@pytest.fixture(autouse=True, scope="session")
def _cleanup():
    """Clean up all test-created notes after test session."""
    yield
    # Teardown: use raw gkeepapi for cleanup
    try:
        import gkeepapi

        keep = gkeepapi.Keep()
        email = os.environ.get("GOOGLE_EMAIL", "")
        token = os.environ.get("GOOGLE_MASTER_TOKEN", "")
        if email and token:
            keep.resume(email, token)
            keep.sync()
            for note_id in _created_note_ids:
                note = keep.get(note_id)
                if note:
                    note.delete()
            for label_id in _created_label_ids:
                for label in keep.labels():
                    if label.id == label_id:
                        keep.deleteLabel(label)
                        break
            keep.sync()
    except Exception:
        pass


@pytest.mark.asyncio
async def test_smoke_full_flow():
    """Test the full lifecycle: create, find, update, trash, restore, delete."""
    from keep_mcp import keep_client

    # Reset singleton for fresh auth
    keep_client._client = None

    # Create a note
    note = await keep_client.create_note("keep-mcp-test: Smoke Test", "Hello from smoke test")
    _created_note_ids.append(note["id"])
    assert note["title"] == "keep-mcp-test: Smoke Test"
    assert note["text"] == "Hello from smoke test"
    assert any(lbl["name"] == "keep-mcp" for lbl in note["labels"])

    # Find the note
    results = await keep_client.find_notes(query="keep-mcp-test: Smoke Test")
    assert any(n["id"] == note["id"] for n in results)

    # Update the note
    updated = await keep_client.update_note(note["id"], text="Updated text")
    assert updated["text"] == "Updated text"

    # Pin the note
    pinned = await keep_client.pin_note(note["id"], True)
    assert pinned["pinned"] is True

    # Unpin
    unpinned = await keep_client.pin_note(note["id"], False)
    assert unpinned["pinned"] is False

    # Trash and restore
    trashed = await keep_client.trash_note(note["id"])
    assert trashed["trashed"] is True

    restored = await keep_client.restore_note(note["id"])
    assert restored["trashed"] is False

    # Permanent delete (requires UNSAFE_MODE)
    result = await keep_client.delete_note(note["id"])
    assert result["status"] == "deleted"


@pytest.mark.asyncio
async def test_smoke_list_operations():
    """Test checklist creation and item operations."""
    from keep_mcp import keep_client

    keep_client._client = None

    # Create a list
    note = await keep_client.create_list(
        "keep-mcp-test: Shopping",
        [("Milk", False), ("Eggs", False)],
    )
    _created_note_ids.append(note["id"])
    assert note["type"] == "list"
    assert len(note["list_items"]) == 2

    # Add an item
    item = await keep_client.add_list_item(note["id"], "Bread")
    assert item["text"] == "Bread"

    # Update an item
    updated = await keep_client.update_list_item(
        note["id"], note["list_items"][0]["id"], checked=True
    )
    assert updated["checked"] is True

    # Delete an item
    result = await keep_client.delete_list_item(note["id"], note["list_items"][1]["id"])
    assert result["status"] == "deleted"


@pytest.mark.asyncio
async def test_smoke_label_operations():
    """Test label creation, assignment, and deletion."""
    from keep_mcp import keep_client

    keep_client._client = None

    # Create a label
    label = await keep_client.create_label("keep-mcp-test-label")
    _created_label_ids.append(label["id"])
    assert label["name"] == "keep-mcp-test-label"

    # List labels
    all_labels = await keep_client.list_labels()
    assert any(lbl["id"] == label["id"] for lbl in all_labels)

    # Create a note and add label
    note = await keep_client.create_note("keep-mcp-test: Label Test", "Testing labels")
    _created_note_ids.append(note["id"])

    result = await keep_client.add_label_to_note(note["id"], label["id"])
    assert any(lbl["id"] == label["id"] for lbl in result["labels"])

    # Remove label
    result = await keep_client.remove_label_from_note(note["id"], label["id"])
    assert not any(lbl["id"] == label["id"] for lbl in result["labels"])

    # Delete label (requires UNSAFE_MODE)
    result = await keep_client.delete_label(label["id"])
    assert result["status"] == "deleted"
