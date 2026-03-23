import os
from unittest.mock import MagicMock, patch

import pytest

from keep_mcp import keep_client


class FakeLabel:
    def __init__(self, id_val: str, name: str):
        self.id = id_val
        self.name = name


class FakeLabelManager:
    def __init__(self, labels: list[FakeLabel] | None = None):
        self._labels = labels or []

    def all(self):
        return self._labels

    def add(self, label):
        self._labels.append(label)

    def remove(self, label):
        self._labels = [lbl for lbl in self._labels if lbl.id != label.id]


class FakeTimestamps:
    def __init__(self):
        self.created = "2026-01-01T00:00:00Z"
        self.updated = "2026-01-02T00:00:00Z"


class FakeNote:
    def __init__(
        self,
        id_val: str = "note-1",
        title: str = "Test Note",
        text: str = "Hello",
        color=None,
        pinned: bool = False,
        archived: bool = False,
        trashed: bool = False,
        labels: list[FakeLabel] | None = None,
    ):
        self.id = id_val
        self.title = title
        self.text = text
        self.color = color
        self.pinned = pinned
        self.archived = archived
        self.trashed = trashed
        self.labels = FakeLabelManager(labels)
        self.timestamps = FakeTimestamps()
        self.blobs = []


class FakeListItem:
    def __init__(self, id_val: str = "item-1", text: str = "Buy milk", checked: bool = False):
        self.id = id_val
        self.text = text
        self.checked = checked


class FakeList(FakeNote):
    def __init__(self, items: list[FakeListItem] | None = None, **kwargs):
        super().__init__(**kwargs)
        self.items = items or []


# Patch gnode.List for isinstance checks
@pytest.fixture(autouse=True)
def _patch_gnode_list():
    with patch("keep_mcp.keep_client.gnode.List", FakeList):
        yield


# --- Serialization Tests ---


def test_serialize_note_basic():
    note = FakeNote(title="My Note", text="Some text")
    result = keep_client.serialize_note(note)
    assert result["id"] == "note-1"
    assert result["title"] == "My Note"
    assert result["text"] == "Some text"
    assert result["type"] == "note"
    assert result["pinned"] is False
    assert result["archived"] is False
    assert result["trashed"] is False
    assert result["labels"] == []
    assert "timestamps" in result


def test_serialize_note_with_labels():
    label = FakeLabel("lbl-1", "keep-mcp")
    note = FakeNote(labels=[label])
    result = keep_client.serialize_note(note)
    assert len(result["labels"]) == 1
    assert result["labels"][0]["name"] == "keep-mcp"


def test_serialize_list_note():
    items = [FakeListItem("i1", "Item A", False), FakeListItem("i2", "Item B", True)]
    note = FakeList(id_val="list-1", title="Shopping", items=items)
    result = keep_client.serialize_note(note)
    assert result["type"] == "list"
    assert len(result["list_items"]) == 2
    assert result["list_items"][0]["text"] == "Item A"
    assert result["list_items"][1]["checked"] is True


def test_serialize_list_item():
    item = FakeListItem("item-1", "Buy eggs", True)
    result = keep_client.serialize_list_item(item)
    assert result == {"id": "item-1", "text": "Buy eggs", "checked": True}


def test_serialize_label():
    label = FakeLabel("lbl-1", "work")
    result = keep_client.serialize_label(label)
    assert result == {"id": "lbl-1", "name": "work"}


# --- Safety Check Tests ---


def test_has_keep_mcp_label_true():
    label = FakeLabel("lbl-1", "keep-mcp")
    note = FakeNote(labels=[label])
    assert keep_client._has_keep_mcp_label(note) is True


def test_has_keep_mcp_label_false():
    note = FakeNote(labels=[])
    assert keep_client._has_keep_mcp_label(note) is False


def test_has_keep_mcp_label_other_label():
    label = FakeLabel("lbl-1", "personal")
    note = FakeNote(labels=[label])
    assert keep_client._has_keep_mcp_label(note) is False


def test_can_modify_note_with_label():
    label = FakeLabel("lbl-1", "keep-mcp")
    note = FakeNote(labels=[label])
    assert keep_client._can_modify_note(note) is True


def test_can_modify_note_without_label():
    note = FakeNote(labels=[])
    assert keep_client._can_modify_note(note) is False


@patch.dict(os.environ, {"UNSAFE_MODE": "true"})
def test_can_modify_note_unsafe_mode():
    note = FakeNote(labels=[])
    assert keep_client._can_modify_note(note) is True


@patch.dict(os.environ, {"UNSAFE_MODE": "True"})
def test_can_modify_note_unsafe_mode_capitalized():
    note = FakeNote(labels=[])
    assert keep_client._can_modify_note(note) is True


@patch.dict(os.environ, {"UNSAFE_MODE": "TRUE"})
def test_can_modify_note_unsafe_mode_uppercase():
    note = FakeNote(labels=[])
    assert keep_client._can_modify_note(note) is True


@patch.dict(os.environ, {"UNSAFE_MODE": "1"})
def test_can_modify_note_unsafe_mode_not_true_string():
    note = FakeNote(labels=[])
    assert keep_client._can_modify_note(note) is False


@patch.dict(os.environ, {"UNSAFE_MODE": "yes"})
def test_can_modify_note_unsafe_mode_yes():
    note = FakeNote(labels=[])
    assert keep_client._can_modify_note(note) is False


@patch.dict(os.environ, {"UNSAFE_MODE": ""})
def test_can_modify_note_unsafe_mode_empty():
    note = FakeNote(labels=[])
    assert keep_client._can_modify_note(note) is False


# --- Label Bootstrap Tests ---


def test_get_or_create_label_existing():
    mock_keep = MagicMock()
    existing_label = FakeLabel("lbl-1", "keep-mcp")
    mock_keep.findLabel.return_value = existing_label
    result = keep_client._get_or_create_keep_mcp_label(mock_keep)
    assert result == existing_label
    mock_keep.createLabel.assert_not_called()


def test_get_or_create_label_missing():
    mock_keep = MagicMock()
    mock_keep.findLabel.return_value = None
    new_label = FakeLabel("lbl-new", "keep-mcp")
    mock_keep.createLabel.return_value = new_label
    result = keep_client._get_or_create_keep_mcp_label(mock_keep)
    assert result == new_label
    mock_keep.createLabel.assert_called_once_with("keep-mcp")


# --- Auth Tests ---


def test_get_client_missing_credentials():
    keep_client._client = None
    with patch.dict(os.environ, {"GOOGLE_EMAIL": "", "GOOGLE_MASTER_TOKEN": ""}, clear=False):
        with pytest.raises(RuntimeError, match="Missing credentials"):
            keep_client.get_client()


def test_get_client_missing_token():
    keep_client._client = None
    with patch.dict(
        os.environ, {"GOOGLE_EMAIL": "test@test.com", "GOOGLE_MASTER_TOKEN": ""}, clear=False
    ):
        with pytest.raises(RuntimeError, match="Missing credentials"):
            keep_client.get_client()
