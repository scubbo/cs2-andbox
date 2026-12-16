#!/usr/bin/env python3
"""Extract sv_password from CS2's relay_test.cfg."""

import re
import sys

PASSWORD_RE = re.compile(r'^\s*sv_password\s+(?:"([^"]*)"|(\S+))')


def extract_password(cfg_text: str) -> str:
    password = ""
    for line in cfg_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        match = PASSWORD_RE.match(stripped)
        if match:
            password = match.group(1) if match.group(1) is not None else match.group(2)

    if not password:
        raise ValueError("No sv_password found in relay_test.cfg.")
    return password


def main() -> None:
    try:
        print(extract_password(sys.stdin.read()))
    except ValueError as err:
        raise SystemExit(str(err)) from err


if __name__ == "__main__":
    main()
