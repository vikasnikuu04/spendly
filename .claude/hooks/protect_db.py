#!/usr/bin/env python3
"""PreToolUse hook (Bash): block commands that delete or clobber expense_tracker.db."""
import json
import re
import sys

PROTECTED = "expense_tracker.db"

# Commands that remove/overwrite/move a file when it is an argument.
DESTRUCTIVE = re.compile(
    r"(?<![\w-])(rm|unlink|rmdir|shred|truncate|mv|trash|srm)(?![\w-])"
    r"|find\b.*-delete"
    r"|os\.(remove|unlink)|shutil\.(rmtree|move)|\.unlink\(",
)
# Redirect that truncates the db: `> expense_tracker.db` (but not `>>`)
TRUNCATE = re.compile(r"(?<!>)>\s*['\"]?[^\s'\"]*" + re.escape(PROTECTED))


def main():
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    cmd = data.get("tool_input", {}).get("command", "") or ""
    if PROTECTED not in cmd and "*.db" not in cmd:
        return 0
    if DESTRUCTIVE.search(cmd) or TRUNCATE.search(cmd):
        print(
            f"BLOCKED: {PROTECTED} is protected from deletion/overwrite. "
            "Ask the user to do it manually if it is really intended.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
