#!/usr/bin/env python3
"""Configure Steam Datagram Relay settings in CS2's gameinfo_branchspecific.gi."""

from pathlib import Path
import re
import sys

REQUIRED_SETTINGS = [
    ("ConVars", "net_p2p_listen_dedicated", "1"),
    ("NetworkSystem", "CreateListenSocketP2P", "2"),
]


def configure_gameinfo(text: str) -> str:
    # A stock installation has ConVars, but can omit NetworkSystem.
    if "NetworkSystem" not in text:
        head, end, tail = text.rpartition("}")
        if not end or tail.strip():
            raise ValueError("Unexpected GameInfo layout. No changes made.")
        text = head + "\tNetworkSystem\n\t{\n\t}\n" + end + tail

    for block, key, value in REQUIRED_SETTINGS:
        pattern = rf'(?m)^[ \t]*"?{block}"?\s*\{{([^{{}}]*)\}}'
        sections = list(re.finditer(pattern, text))
        if len(sections) != 1:
            raise ValueError(f"Unexpected {block} layout. No changes made.")
        section = sections[0]
        if key in text:
            value_pattern = rf'(?m)^\s*"?{key}"?\s+"?{value}"?\s*$'
            if not re.search(value_pattern, section.group(1)):
                raise ValueError(f"Conflicting {key}. No changes made.")
            continue
        pos = section.start(1)
        text = text[:pos] + f'\n\t\t"{key}" "{value}"' + text[pos:]

    return text


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("gameinfo_branchspecific.gi")
    original = target.read_text(encoding="utf-8")
    try:
        updated = configure_gameinfo(original)
    except ValueError as err:
        raise SystemExit(str(err)) from err

    if updated != original:
        target.write_text(updated, encoding="utf-8")
    print("Relay settings ready.")


if __name__ == "__main__":
    main()
