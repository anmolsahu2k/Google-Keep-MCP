import json
from typing import Any

from mcp.server.fastmcp import FastMCP

from keep_mcp import keep_client

mcp = FastMCP("Google Keep")


def _validate_string(value: str | None, name: str, max_length: int) -> None:
    if value is not None and len(value) > max_length:
        raise ValueError(f"{name} exceeds maximum length of {max_length} characters.")


def _success(data: Any) -> str:
    return json.dumps(data, indent=2, default=str)


def _error(message: str) -> str:
    return json.dumps({"error": message})


# --- Search & Retrieval ---


@mcp.tool()
async def find(
    query: str | None = None,
    labels: list[str] | None = None,
    colors: list[str] | None = None,
    pinned: bool | None = None,
    archived: bool | None = None,
    trashed: bool | None = None,
) -> str:
    """Search notes with optional filters. Returns matching notes."""
    try:
        _validate_string(query, "query", keep_client.MAX_QUERY_LENGTH)
        result = await keep_client.find_notes(
            query=query,
            labels=labels,
            colors=colors,
            pinned=pinned,
            archived=archived,
            trashed=trashed,
        )
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def get_note(note_id: str) -> str:
    """Get a specific note by its ID."""
    try:
        result = await keep_client.get_note(note_id)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def list_note_media(note_id: str) -> str:
    """List media attachments on a note."""
    try:
        result = await keep_client.list_note_media(note_id)
        return _success(result)
    except Exception as e:
        return _error(str(e))


# --- Note CRUD ---


@mcp.tool()
async def create_note(title: str, text: str = "") -> str:
    """Create a new text note. Auto-applies the 'keep-mcp' safety label."""
    try:
        _validate_string(title, "title", keep_client.MAX_TITLE_LENGTH)
        _validate_string(text, "text", keep_client.MAX_TEXT_LENGTH)
        result = await keep_client.create_note(title, text)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def create_list(title: str, items: list[str] | None = None) -> str:
    """Create a new checklist note. Auto-applies the 'keep-mcp' safety label.
    Items are provided as a list of strings (all unchecked by default)."""
    try:
        _validate_string(title, "title", keep_client.MAX_TITLE_LENGTH)
        item_list = items or []
        if len(item_list) > keep_client.MAX_LIST_ITEMS:
            raise ValueError(
                f"Too many items ({len(item_list)}). Maximum is {keep_client.MAX_LIST_ITEMS}."
            )
        for item_text in item_list:
            _validate_string(item_text, "item text", keep_client.MAX_ITEM_TEXT_LENGTH)
        tuples = [(text, False) for text in item_list]
        result = await keep_client.create_list(title, tuples)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def update_note(note_id: str, title: str | None = None, text: str | None = None) -> str:
    """Update a note's title and/or text content."""
    try:
        _validate_string(title, "title", keep_client.MAX_TITLE_LENGTH)
        _validate_string(text, "text", keep_client.MAX_TEXT_LENGTH)
        result = await keep_client.update_note(note_id, title=title, text=text)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def set_note_color(note_id: str, color: str) -> str:
    """Set the color of a note. Valid colors: WHITE, RED, ORANGE, YELLOW, GREEN,
    TEAL, BLUE, DARK_BLUE, PURPLE, PINK, BROWN, GRAY."""
    try:
        result = await keep_client.set_note_color(note_id, color)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def delete_note(note_id: str) -> str:
    """Permanently delete a note. Requires UNSAFE_MODE=true.
    Use trash_note for reversible deletion."""
    try:
        result = await keep_client.delete_note(note_id)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def restore_note(note_id: str) -> str:
    """Restore a note from trash. Only works on trashed notes,
    not permanently deleted ones."""
    try:
        result = await keep_client.restore_note(note_id)
        return _success(result)
    except Exception as e:
        return _error(str(e))


# --- Note State ---


@mcp.tool()
async def pin_note(note_id: str, pinned: bool = True) -> str:
    """Pin or unpin a note."""
    try:
        result = await keep_client.pin_note(note_id, pinned)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def archive_note(note_id: str, archived: bool = True) -> str:
    """Archive or unarchive a note."""
    try:
        result = await keep_client.archive_note(note_id, archived)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def trash_note(note_id: str) -> str:
    """Move a note to trash. This is reversible with restore_note."""
    try:
        result = await keep_client.trash_note(note_id)
        return _success(result)
    except Exception as e:
        return _error(str(e))


# --- Checklist Operations ---


@mcp.tool()
async def add_list_item(note_id: str, text: str, checked: bool = False) -> str:
    """Add an item to a checklist note."""
    try:
        _validate_string(text, "item text", keep_client.MAX_ITEM_TEXT_LENGTH)
        result = await keep_client.add_list_item(note_id, text, checked)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def update_list_item(
    note_id: str,
    item_id: str,
    text: str | None = None,
    checked: bool | None = None,
) -> str:
    """Update a checklist item's text and/or checked state."""
    try:
        _validate_string(text, "item text", keep_client.MAX_ITEM_TEXT_LENGTH)
        result = await keep_client.update_list_item(note_id, item_id, text=text, checked=checked)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def delete_list_item(note_id: str, item_id: str) -> str:
    """Remove an item from a checklist note."""
    try:
        result = await keep_client.delete_list_item(note_id, item_id)
        return _success(result)
    except Exception as e:
        return _error(str(e))


# --- Label Management ---


@mcp.tool()
async def list_labels() -> str:
    """List all labels in Google Keep."""
    try:
        result = await keep_client.list_labels()
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def create_label(name: str) -> str:
    """Create a new label."""
    try:
        _validate_string(name, "label name", keep_client.MAX_LABEL_NAME_LENGTH)
        result = await keep_client.create_label(name)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def delete_label(label_id: str) -> str:
    """Delete a label. Requires UNSAFE_MODE=true as this is globally destructive."""
    try:
        result = await keep_client.delete_label(label_id)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def add_label_to_note(note_id: str, label_id: str) -> str:
    """Add a label to a note."""
    try:
        result = await keep_client.add_label_to_note(note_id, label_id)
        return _success(result)
    except Exception as e:
        return _error(str(e))


@mcp.tool()
async def remove_label_from_note(note_id: str, label_id: str) -> str:
    """Remove a label from a note."""
    try:
        result = await keep_client.remove_label_from_note(note_id, label_id)
        return _success(result)
    except Exception as e:
        return _error(str(e))


def main():
    import sys

    if "--sse" in sys.argv:
        mcp.run(transport="sse")
    else:
        mcp.run()
