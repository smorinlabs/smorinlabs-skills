# Repo index format

An index is an ordinary GitHub repository that holds one JSON file per indexed
repo. `repo-finder` reads it; `repo-index-update` changes it. It is optional.

```text
index.json                     {"schema_version": 1}
repos/<owner>/<name>.json      one entry
```

A script that meets a different `schema_version` stops using the index and says so.

## Entry

```json
{
  "github": {
    "id": 123456789,
    "full_name": "example-org/photo-sorter",
    "url": "https://github.com/example-org/photo-sorter",
    "visibility": "public",
    "archived": false,
    "fork": false,
    "default_branch": "main",
    "description": "Sort photos by date and place",
    "topics": [],
    "languages": {"Python": 92, "Shell": 8}
  },
  "curated": {
    "summary": "Files photos into folders by the date and place they were taken.",
    "topics": ["photos", "exif", "cli"],
    "kind": "active",
    "status": "draft",
    "readme_sha": null
  }
}
```

`github` holds facts, written only by the script:

- `id` identifies the repo. A rename moves the file and keeps `curated`.
- `languages` are whole percentages of the bytes in each language.
- Fast-changing values, such as the last push, and paths on a computer are never stored.

`curated` holds judgment:

| Field | Values |
|---|---|
| `summary` | One line, 1 to 200 characters |
| `topics` | 1 to 8 values of lower-case words joined by hyphens |
| `kind` | `active`, `placeholder` (a reserved name), or `test` |
| `status` | `draft`, or `reviewed` once the owner approves it |
| `readme_sha` | Git blob SHA of the README the summary is based on, or `null` |

A `reviewed` entry is locked: its curated fields change only when the owner asks.
Refreshing facts never changes `curated`.
