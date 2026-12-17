# wikilink-converter

Converts Obsidian-style wikilinks (`[[target|label]]`) to plain text or Confluence-compatible links for Markdown documents before publishing to external platforms.

## Purpose

Before publishing a Markdown document to Confluence, internal repository wikilinks must be converted to plain text or external links, since Confluence's Markdown importer cannot resolve repository-internal links.

## Usage

Convert a file to stdout:
```bash
python3 wikilink_converter.py input.md
```

Convert to an output file:
```bash
python3 wikilink_converter.py input.md --out output.md
```

Convert from stdin:
```bash
cat input.md | python3 wikilink_converter.py
```

Convert with URL mapping (for Confluence links):
```bash
python3 wikilink_converter.py input.md --map urls.json --as-links --out output.md
```

## Transformations

By default (plain text mode):

| Input | Output |
|-------|--------|
| `[[target\|label]]` | `label` |
| `[[target]]` | `target` |
| `[[target#Heading]]` | `Heading` |
| `[[target\\|label]]` | `label` (escaped pipe) |

With `--map urls.json --as-links` (Confluence link mode):

| Input | Output |
|-------|--------|
| `[[target\|label]]` | `[label](https://...target)` |
| `[[target]]` | `[target](https://...target)` |

A URL mapping file is a JSON object mapping target names to their URLs:

```json
{
  "DesignDoc": "https://confluence.example.com/spaces/PROJ/pages/123456",
  "Architecture": "https://confluence.example.com/spaces/PROJ/pages/789012"
}
```

## Flags

- `--out FILE`: Write output to FILE instead of stdout
- `--map FILE`: JSON file mapping target names to URLs (required for `--as-links`)
- `--as-links`: Emit Confluence-style `[label](url)` links instead of plain text (requires `--map`)

## Integration with ExternalDocPass

Add this tool to the Publish pass before uploading to Confluence:

```bash
python3 Tools/wikilink-converter/wikilink_converter.py <draft.md> --out <draft-converted.md>
# Review the output, then publish draft-converted.md to Confluence
```
