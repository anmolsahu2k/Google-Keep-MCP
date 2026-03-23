import asyncio
import os
from typing import Any

import gkeepapi
from gkeepapi import node as gnode

KEEP_MCP_LABEL = "keep-mcp"
MAX_TITLE_LENGTH = 1000
MAX_TEXT_LENGTH = 50000
MAX_LIST_ITEMS = 500
MAX_ITEM_TEXT_LENGTH = 1000
MAX_LABEL_NAME_LENGTH = 100
MAX_QUERY_LENGTH = 500

_client: gkeepapi.Keep | None = None
_sync_lock = asyncio.Lock()


def _is_unsafe_mode() -> bool:
    return os.environ.get("UNSAFE_MODE", "").strip().lower() == "true"


def get_client() -> gkeepapi.Keep:
    global _client
    if _client is not None:
        return _client

    email = os.environ.get("GOOGLE_EMAIL")
    token = os.environ.get("GOOGLE_MASTER_TOKEN")
    if not email or not token:
        raise RuntimeError(
            "Missing credentials. Set GOOGLE_EMAIL and GOOGLE_MASTER_TOKEN environment variables."
        )

    keep = gkeepapi.Keep()
    try:
        keep.resume(email, token)
    except Exception:
        raise RuntimeError(
            "Failed to authenticate with Google Keep. Check GOOGLE_EMAIL and GOOGLE_MASTER_TOKEN."
        )

    _client = keep
    return _client


def _get_or_create_keep_mcp_label(keep: gkeepapi.Keep) -> gnode.Label:
    label = keep.findLabel(KEEP_MCP_LABEL)
    if label is None:
        label = keep.createLabel(KEEP_MCP_LABEL)
    return label


def _can_modify_note(note: gnode.TopLevelNode) -> bool:
    if _is_unsafe_mode():
        return True
    return _has_keep_mcp_label(note)


def _has_keep_mcp_label(note: gnode.TopLevelNode) -> bool:
    for label in note.labels.all():
        if label.name == KEEP_MCP_LABEL:
            return True
    return False


def serialize_note(note: gnode.TopLevelNode) -> dict[str, Any]:
    result: dict[str, Any] = {
        "id": note.id,
        "title": note.title,
        "color": note.color.name if note.color else None,
        "pinned": note.pinned,
        "archived": note.archived,
        "trashed": note.trashed,
        "labels": [serialize_label(label) for label in note.labels.all()],
        "timestamps": {
            "created": str(note.timestamps.created),
            "updated": str(note.timestamps.updated),
        },
    }

    if isinstance(note, gnode.List):
        result["type"] = "list"
        result["list_items"] = [serialize_list_item(item) for item in note.items]
    else:
        result["type"] = "note"
        result["text"] = note.text

    return result


def serialize_list_item(item: gnode.ListItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "text": item.text,
        "checked": item.checked,
    }


def serialize_label(label: gnode.Label) -> dict[str, Any]:
    return {
        "id": label.id,
        "name": label.name,
    }


# --- Public locked methods ---


async def find_notes(
    query: str | None = None,
    labels: list[str] | None = None,
    colors: list[str] | None = None,
    pinned: bool | None = None,
    archived: bool | None = None,
    trashed: bool | None = None,
) -> list[dict[str, Any]]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()

        kwargs: dict[str, Any] = {}
        if query:
            kwargs["query"] = query
        if labels:
            label_objs = []
            for label_name in labels:
                label_obj = keep.findLabel(label_name)
                if label_obj:
                    label_objs.append(label_obj)
            if label_objs:
                kwargs["labels"] = label_objs
        if colors:
            color_objs = []
            for color_name in colors:
                try:
                    color_objs.append(gnode.ColorValue[color_name.upper()])
                except KeyError:
                    pass
            if color_objs:
                kwargs["colors"] = color_objs
        if pinned is not None:
            kwargs["pinned"] = pinned
        if archived is not None:
            kwargs["archived"] = archived
        if trashed is not None:
            kwargs["trashed"] = trashed

        notes = list(keep.find(**kwargs))
        return [serialize_note(note) for note in notes]


async def get_note(note_id: str) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        return serialize_note(note)


async def list_note_media(note_id: str) -> list[dict[str, Any]]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        media = []
        for blob in note.blobs:
            media.append(
                {
                    "type": blob.type.name if hasattr(blob, "type") else "unknown",
                    "id": getattr(blob, "id", None),
                }
            )
        return media


async def create_note(title: str, text: str) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        label = _get_or_create_keep_mcp_label(keep)
        note = keep.createNote(title, text)
        note.labels.add(label)
        keep.sync()
        return serialize_note(note)


async def create_list(title: str, items: list[tuple[str, bool]]) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        label = _get_or_create_keep_mcp_label(keep)
        note = keep.createList(title, items)
        note.labels.add(label)
        keep.sync()
        return serialize_note(note)


async def update_note(
    note_id: str, title: str | None = None, text: str | None = None
) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        if title is not None:
            note.title = title
        if text is not None:
            note.text = text
        keep.sync()
        return serialize_note(note)


async def set_note_color(note_id: str, color: str) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        try:
            color_value = gnode.ColorValue[color.upper()]
        except KeyError:
            valid = [c.name for c in gnode.ColorValue]
            raise ValueError(f"Invalid color '{color}'. Valid colors: {valid}")
        note.color = color_value
        keep.sync()
        return serialize_note(note)


async def delete_note(note_id: str) -> dict[str, str]:
    if not _is_unsafe_mode():
        raise PermissionError(
            "delete_note permanently deletes notes and requires UNSAFE_MODE=true."
        )
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        note.delete()
        keep.sync()
        return {"status": "deleted", "note_id": note_id}


async def restore_note(note_id: str) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        note.untrash()
        keep.sync()
        return serialize_note(note)


async def pin_note(note_id: str, pinned: bool) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        note.pinned = pinned
        keep.sync()
        return serialize_note(note)


async def archive_note(note_id: str, archived: bool) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        note.archived = archived
        keep.sync()
        return serialize_note(note)


async def trash_note(note_id: str) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        note.trash()
        keep.sync()
        return serialize_note(note)


async def add_list_item(note_id: str, text: str, checked: bool = False) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not isinstance(note, gnode.List):
            raise ValueError(f"Note '{note_id}' is not a list.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        item = note.add(text, checked)
        keep.sync()
        return serialize_list_item(item)


async def update_list_item(
    note_id: str,
    item_id: str,
    text: str | None = None,
    checked: bool | None = None,
) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not isinstance(note, gnode.List):
            raise ValueError(f"Note '{note_id}' is not a list.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        target = None
        for item in note.items:
            if item.id == item_id:
                target = item
                break
        if target is None:
            raise ValueError(f"List item '{item_id}' not found in note '{note_id}'.")
        if text is not None:
            target.text = text
        if checked is not None:
            target.checked = checked
        keep.sync()
        return serialize_list_item(target)


async def delete_list_item(note_id: str, item_id: str) -> dict[str, str]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not isinstance(note, gnode.List):
            raise ValueError(f"Note '{note_id}' is not a list.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        target = None
        for item in note.items:
            if item.id == item_id:
                target = item
                break
        if target is None:
            raise ValueError(f"List item '{item_id}' not found in note '{note_id}'.")
        target.delete()
        keep.sync()
        return {"status": "deleted", "item_id": item_id}


async def list_labels() -> list[dict[str, Any]]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        return [serialize_label(label) for label in keep.labels()]


async def create_label(name: str) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        existing = keep.findLabel(name)
        if existing:
            raise ValueError(f"Label '{name}' already exists.")
        label = keep.createLabel(name)
        keep.sync()
        return serialize_label(label)


async def delete_label(label_id: str) -> dict[str, str]:
    if not _is_unsafe_mode():
        raise PermissionError("delete_label is globally destructive and requires UNSAFE_MODE=true.")
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        target = None
        for label in keep.labels():
            if label.id == label_id:
                target = label
                break
        if target is None:
            raise ValueError(f"Label with ID '{label_id}' not found.")
        keep.deleteLabel(target)
        keep.sync()
        return {"status": "deleted", "label_id": label_id}


async def add_label_to_note(note_id: str, label_id: str) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        target_label = None
        for label in keep.labels():
            if label.id == label_id:
                target_label = label
                break
        if target_label is None:
            raise ValueError(f"Label with ID '{label_id}' not found.")
        note.labels.add(target_label)
        keep.sync()
        return serialize_note(note)


async def remove_label_from_note(note_id: str, label_id: str) -> dict[str, Any]:
    async with _sync_lock:
        keep = get_client()
        keep.sync()
        note = keep.get(note_id)
        if note is None:
            raise ValueError(f"Note with ID '{note_id}' not found.")
        if not _can_modify_note(note):
            raise PermissionError(
                f"Note does not have '{KEEP_MCP_LABEL}' label. "
                "Add the label or set UNSAFE_MODE=true."
            )
        target_label = None
        for label in keep.labels():
            if label.id == label_id:
                target_label = label
                break
        if target_label is None:
            raise ValueError(f"Label with ID '{label_id}' not found.")
        note.labels.remove(target_label)
        keep.sync()
        return serialize_note(note)
