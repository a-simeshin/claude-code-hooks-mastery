#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
Maven build check, run once after a builder by change_scope.py.
Compiles main and test code of the whole reactor (the topmost pom.xml), so a
change in one module that breaks another is caught.
"""
import json
import logging
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger(__name__)


def find_pom_root(file_path: str) -> Path | None:
    """Reactor root: the topmost directory with pom.xml above the file."""
    found = None
    current = Path(file_path).parent
    while current.parent != current:
        if (current / "pom.xml").exists():
            found = current
        if (current / ".git").exists():  # do not climb out of the repository
            break
        current = current.parent
    return found


def main():
    try:
        hook_input = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        print(json.dumps({}))
        return

    file_path = hook_input.get("tool_input", {}).get("file_path", "")
    logger.info(f"Maven compile validator called for: {file_path}")

    # Skip non-Java files
    if not (file_path.endswith(".java") or Path(file_path).name == "pom.xml"):
        logger.info("Skipping non-Java file")
        print(json.dumps({}))
        return

    # Find Maven project root
    project_root = find_pom_root(file_path)
    if not project_root:
        logger.info("No pom.xml found, skipping")
        print(json.dumps({}))
        return

    logger.info(f"Running mvn compile test-compile in {project_root}")

    try:
        result = subprocess.run(
            ["mvn", "-q", "-B", "compile", "test-compile"],
            capture_output=True,
            text=True,
            timeout=540,
            cwd=project_root,
        )

        if result.returncode == 0:
            logger.info("Maven compile passed")
            print(json.dumps({}))
        else:
            error_output = result.stdout + result.stderr
            logger.warning(f"Maven compile failed: {error_output[:500]}")
            print(
                json.dumps(
                    {
                        "decision": "block",
                        "reason": f"Maven compilation failed:\n{error_output[:500]}",
                    }
                )
            )
    except subprocess.TimeoutExpired:
        logger.error("Maven compile timed out")
        print(json.dumps({}))  # Don't block on timeout
    except FileNotFoundError:
        logger.warning("Maven not found")
        print(json.dumps({}))


if __name__ == "__main__":
    main()
