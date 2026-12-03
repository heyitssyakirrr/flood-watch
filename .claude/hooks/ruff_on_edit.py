"""Claude Code hook: after Claude edits a Python file, format and auto-fix it with ruff.

Reads the hook payload (JSON) from stdin. Never blocks Claude: always exits 0.
"""

from __future__ import annotations

import json
import subprocess
import sys


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    tool_input = payload.get("tool_input") or {}
    path = tool_input.get("file_path") or ""
    if not path.endswith(".py"):
        return
    subprocess.run([sys.executable, "-m", "ruff", "format", "--quiet", path], check=False)
    subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--fix", "--quiet", path],
        check=False,
    )


if __name__ == "__main__":
    main()
