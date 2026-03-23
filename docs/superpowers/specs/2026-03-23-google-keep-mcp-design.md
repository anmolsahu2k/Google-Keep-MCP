# Google Keep MCP Server — Design Spec

## Context

The user wants to connect their Google Keep to Claude so it can read and manage notes, lists, and labels. There is no official Google Keep API, so we use the unofficial `gkeepapi` Python library — the same proven approach used by [feuerdev/keep-mcp](https://github.com/feuerdev/keep-mcp). We are building our own clean implementation from scratch.

## Architecture

Python MCP server with two core modules:

```
google-keep-mcp/
├── pyproject.toml          # Dependencies, entry point, build config
├── Makefile                # Dev commands: install, start, test, lint
├── src/
│   └── keep_mcp/
│       ├── __init__.py
│       ├── __main__.py     # Entry point → calls server.main()
│       ├── server.py       # MCP server setup + all 20 tool handlers
│       └── keep_client.py  # gkeepapi wrapper: auth, serialization, safety
└── tests/
    ├── test_keep_client.py # Unit tests (mocked gkeepapi)
    └── test_smoke.py       # Integration tests (real account, skipped by default)
```

### Core Modules

**`keep_client.py`** — Google Keep API wrapper
- `get_client()` — Singleton pattern, authenticates with `GOOGLE_EMAIL` + `GOOGLE_MASTER_TOKEN` env vars
- `serialize_note()` — Converts gkeepapi note objects to dictionaries (id, title, text/list_items, labels, color, pinned, archived, trashed, timestamps)
- `serialize_list_item()` — Serializes checklist items
- `serialize_label()` — Serializes label metadata
- `has_keep_mcp_label()` — Checks if a note has the safety label
- `can_modify_note()` — Returns True if note can be modified (has label OR UNSAFE_MODE=true)

**`server.py`** — MCP server with tool handlers
- Creates MCP server instance
- Registers all 20 tools
- Each tool handler validates input, calls keep_client, returns serialized JSON
- Error handling wraps all operations

### Dependencies

- `gkeepapi>=0.16.0` — Unofficial Google Keep API
- `mcp[cli]` — MCP framework with CLI support
- Dev: `pytest`, `ruff`

## MCP Tools (20)

### Search & Retrieval (3)
| Tool | Parameters | Description |
|------|-----------|-------------|
| `find` | query?, labels?, colors?, pinned?, archived?, trashed? | Search notes with filters |
| `get_note` | note_id | Get a specific note by ID |
| `list_note_media` | note_id | List media attachments on a note |

### Note CRUD (6)
| Tool | Parameters | Description |
|------|-----------|-------------|
| `create_note` | title, text | Create a text note |
| `create_list` | title, items | Create a checklist note |
| `update_note` | note_id, title?, text? | Update note title/text |
| `set_note_color` | note_id, color | Change note color |
| `delete_note` | note_id | Permanently delete a note |
| `restore_note` | note_id | Restore a deleted note |

### Note State (3)
| Tool | Parameters | Description |
|------|-----------|-------------|
| `pin_note` | note_id, pinned | Pin or unpin a note |
| `archive_note` | note_id, archived | Archive or unarchive a note |
| `trash_note` | note_id | Move note to trash |

### Checklist Operations (3)
| Tool | Parameters | Description |
|------|-----------|-------------|
| `add_list_item` | note_id, text, checked? | Add item to a checklist |
| `update_list_item` | note_id, item_id, text?, checked? | Modify a checklist item |
| `delete_list_item` | note_id, item_id | Remove item from checklist |

### Label Management (5)
| Tool | Parameters | Description |
|------|-----------|-------------|
| `list_labels` | — | List all labels |
| `create_label` | name | Create a new label |
| `delete_label` | label_id | Delete a label |
| `add_label_to_note` | note_id, label_id | Add label to a note |
| `remove_label_from_note` | note_id, label_id | Remove label from a note |

## Safety Model

- By default, only notes with a `keep-mcp` label can be modified (create/update/delete/pin/archive/trash/color/checklist ops)
- Read operations (`find`, `get_note`, `list_note_media`, `list_labels`) work on all notes
- `UNSAFE_MODE=true` env var disables the label restriction
- `can_modify_note()` is called before every write operation
- Safety violations return a clear error: "Note does not have 'keep-mcp' label. Add the label or set UNSAFE_MODE=true."

## Authentication

- `GOOGLE_EMAIL` — Google account email
- `GOOGLE_MASTER_TOKEN` — Google Master Token (obtained via gkeepapi's token extraction process)
- Singleton client: authenticated once on first tool call, reused thereafter
- Auth failure returns: "Failed to authenticate. Check GOOGLE_EMAIL and GOOGLE_MASTER_TOKEN."

## Error Handling

- Auth errors → clear message about credentials
- Network errors → "Failed to sync with Google Keep. Check your network connection."
- Note not found → "Note with ID {id} not found."
- Safety violations → message explaining the keep-mcp label requirement
- All errors returned as MCP tool errors (not exceptions)

## Configuration & Integration

**Package manager:** `uv`

**Claude Desktop config** (`claude_desktop_config.json`):
```json
{
  "mcpServers": {
    "google-keep": {
      "command": "uv",
      "args": ["--directory", "/path/to/google-keep-mcp", "run", "keep-mcp"],
      "env": {
        "GOOGLE_EMAIL": "your@email.com",
        "GOOGLE_MASTER_TOKEN": "your-master-token"
      }
    }
  }
}
```

**Makefile targets:**
- `make install` — Install dependencies with uv
- `make start` — Run the MCP server
- `make test` — Run unit tests
- `make smoke` — Run integration smoke tests
- `make lint` — Run ruff linter/formatter

## Verification

1. Run `make install` and confirm dependencies install
2. Run `make test` and confirm unit tests pass
3. Set `GOOGLE_EMAIL` and `GOOGLE_MASTER_TOKEN`, run `make start`
4. Configure Claude Desktop with the MCP server
5. Test from Claude: ask it to list notes, create a note, update it, search for it
6. Verify safety: try modifying a note without the `keep-mcp` label — should fail
7. Run `make lint` and confirm no issues
