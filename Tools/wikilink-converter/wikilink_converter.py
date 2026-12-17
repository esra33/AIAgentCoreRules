#!/usr/bin/env python3
"""Convert Obsidian-style wikilinks to plain text or Confluence links.

Before publishing Markdown to Confluence, convert internal wikilinks ([[target|label]])
to plain text, since Confluence's Markdown importer cannot resolve repository links.
Optionally convert to Confluence-style links if a URL mapping is provided.

Transformations:
    [[target|label]]                   ->  label (plain text, default)
    [[target]]                         ->  target (plain text, default)
    [[target#Heading]]                 ->  Heading (plain text, default)
    [[target\\|label]]                 ->  label (escaped pipe)

With --map (target_url_mapping.json), and --as-links flag:
    [[target|label]]                   ->  [label](https://...target)
    [[target]]                         ->  [target](https://...target)

Usage:
    python3 wikilink_converter.py <input.md>                    # read file, write to stdout
    python3 wikilink_converter.py --out output.md <input.md>    # read file, write to file
    python3 wikilink_converter.py < input.md                    # read from stdin, write to stdout
    python3 wikilink_converter.py --map urls.json --as-links < input.md   # convert with URL mapping

The input file is never modified. By default, wikilinks are converted to plain text labels.
Use --as-links with --map to emit Confluence-style [label](url) links instead.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Optional, Dict, Tuple


WIKILINK = re.compile(r"\[\[([^\]]+)\]\]")


def label_for(inner: str) -> str:
    """Extract the label to display from a wikilink inner content.

    [[target|label]] -> label
    [[target]] -> target (basename)
    [[target#Heading]] -> Heading
    [[target\\|label]] -> label (escaped pipe)
    """
    target, sep, label = inner.replace("\\|", "|").partition("|")
    if sep:
        return label
    page, _, heading = target.partition("#")
    return heading or os.path.basename(page)


def url_for(inner: str, url_map: Dict[str, str]) -> Optional[str]:
    """Resolve a wikilink target to a URL using the provided mapping.

    Returns None if the target is not in the mapping.
    """
    target, sep, label = inner.replace("\\|", "|").partition("|")
    page, _, heading = target.partition("#")

    # Try exact match first, then try without extension
    base = os.path.splitext(os.path.basename(page))[0]

    for key in [page, base]:
        if key in url_map:
            url = url_map[key]
            if heading:
                url += f"#{heading}"
            return url

    return None


def convert_wikilinks(text: str, url_map: Optional[Dict[str, str]] = None,
                     as_links: bool = False) -> str:
    """Convert wikilinks in text to plain text or Confluence links.

    Args:
        text: Markdown text containing wikilinks
        url_map: Optional mapping of target names to URLs
        as_links: If True and url_map is provided, emit [label](url) links;
                  otherwise emit plain text labels

    Returns:
        Text with wikilinks converted
    """
    def replace_wikilink(match):
        inner = match.group(1)
        label = label_for(inner)

        if as_links and url_map:
            url = url_for(inner, url_map)
            if url:
                return f"[{label}]({url})"

        return label

    return WIKILINK.sub(replace_wikilink, text)


def load_url_map(map_file: str) -> Dict[str, str]:
    """Load a JSON mapping file of target names to URLs.

    Expected format:
        {
            "target1": "https://example.com/page1",
            "target2": "https://example.com/page2",
            ...
        }
    """
    with open(map_file, 'r') as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        'input',
        nargs='?',
        help='Input Markdown file (default: stdin)'
    )
    parser.add_argument(
        '--out',
        help='Output file (default: stdout)'
    )
    parser.add_argument(
        '--map',
        help='JSON file with target → URL mapping for --as-links conversion'
    )
    parser.add_argument(
        '--as-links',
        action='store_true',
        help='Convert to Confluence-style [label](url) links using --map; '
             'default is plain text labels'
    )

    args = parser.parse_args()

    # Read input
    if args.input:
        try:
            with open(args.input, 'r') as f:
                text = f.read()
        except FileNotFoundError:
            print(f"Error: input file not found: {args.input}", file=sys.stderr)
            return 1
    else:
        text = sys.stdin.read()

    # Load URL mapping if provided
    url_map = None
    if args.map:
        try:
            url_map = load_url_map(args.map)
        except FileNotFoundError:
            print(f"Error: map file not found: {args.map}", file=sys.stderr)
            return 1
        except json.JSONDecodeError as e:
            print(f"Error: invalid JSON in map file: {e}", file=sys.stderr)
            return 1

    # Warn if --as-links is used without --map
    if args.as_links and not url_map:
        print("Warning: --as-links requires --map (using plain text labels instead)",
              file=sys.stderr)

    # Convert wikilinks
    result = convert_wikilinks(text, url_map, args.as_links and bool(url_map))

    # Write output
    if args.out:
        try:
            with open(args.out, 'w') as f:
                f.write(result)
        except IOError as e:
            print(f"Error: failed to write output file: {e}", file=sys.stderr)
            return 1
    else:
        sys.stdout.write(result)

    return 0


if __name__ == '__main__':
    sys.exit(main())
