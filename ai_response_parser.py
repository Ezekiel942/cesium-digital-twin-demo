"""
AI response parsing and validation helpers for the Digital Twin IDE.

This module implements:
- A strict parser that accepts either JSON-formatted responses or a
  clear delimiter-based format and extracts per-file JavaScript code.
- A JavaScript syntax validator that attempts to use `node` (if
  available) to check syntax without executing the code.
- A processing function that enforces allowed target filenames and
  returns explicit accept/reject results for each file.

Security note: the validator uses `new Function(code)` via a node
process to perform parsing-only validation (no code is executed).
Do not execute untrusted code returned by the AI in the production
environment unless you sandbox it properly.
"""

import json
import re
import shutil
import subprocess
import tempfile
from typing import Dict, Tuple, List, Any


ALLOWED_FILENAMES = {"main.js", "scene.js", "entities.js", "sensors.js"}


def parse_ai_response_text(response_text: str) -> Dict[str, str]:
    """
    Parse AI response text into a mapping { filename: code }.

    Expected strict formats (preferred order):
    1) JSON only response with structure: {"files": {"main.js": "...", ...}}
    2) Delimited blocks of the form:
         --- FILE: <filename> ---
         ```javascript
         <code>
         ```

    Returns a dict mapping filenames to code. If the response cannot
    be parsed, raises ValueError.
    """
    # Try JSON first (most robust)
    try:
        parsed = json.loads(response_text)
        if isinstance(parsed, dict) and "files" in parsed and isinstance(parsed["files"], dict):
            # Ensure only strings are returned
            files = {k: str(v) for k, v in parsed["files"].items()}
            return files
    except Exception:
        pass

    # Fallback: regex extract delimiter-based blocks
    pattern = re.compile(r"---\s*FILE:\s*(?P<filename>[^\n\r]+)\s*---\s*```(?:javascript)?\s*(?P<code>[\s\S]*?)```", re.IGNORECASE)
    matches = pattern.finditer(response_text)
    files: Dict[str, str] = {}
    for m in matches:
        fname = m.group("filename").strip()
        code = m.group("code")
        files[fname] = code

    if files:
        return files

    # Nothing parsed
    raise ValueError("AI response did not follow the expected structured format (JSON or delimited blocks)")


def validate_js_syntax(code: str) -> Tuple[bool, str]:
    """
    Validate JavaScript syntax for `code`.

    Strategy:
    - If `node` is available on PATH, write code to a temporary file and
      attempt to construct a `Function` around it in a node subprocess.
      This checks syntax without executing the code.
    - If `node` is missing, return (False, message) indicating validation
      couldn't be performed (caller may choose to reject or accept).

    Returns (is_valid, message). `message` contains `OK` or the
    syntax error text.
    """
    node_path = shutil.which("node")
    if not node_path:
        return False, "node runtime not available for syntax validation"

    # Write to temp file and ask node to parse via new Function
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        tmp_path = tf.name

    # Use node to attempt creating a Function from the file contents
    # This compiles the code and raises a SyntaxError if invalid,
    # but does not execute the code.
    # We read the file inside node to avoid quoting issues.
    node_cmd = [
        node_path,
        "-e",
        (
            "const fs=require('fs');"
            "try{const code=fs.readFileSync('" + tmp_path.replace("\\", "\\\\") + "','utf8');"
            "new Function(code);console.log('OK');}"
            "catch(e){console.error(e && e.stack ? e.stack : e.toString());process.exit(2);}"
        ),
    ]

    try:
        completed = subprocess.run(node_cmd, capture_output=True, text=True, timeout=10)
        stdout = completed.stdout.strip()
        stderr = completed.stderr.strip()
        if completed.returncode == 0 and "OK" in stdout:
            return True, "OK"
        else:
            # Return stderr as the syntax error message
            return False, stderr or stdout or "Unknown node parsing error"
    except subprocess.TimeoutExpired:
        return False, "node validation timed out"
    except Exception as e:
        return False, f"node validation error: {e}"
    finally:
        try:
            # Best-effort cleanup; ignore errors
            import os

            os.remove(tmp_path)
        except Exception:
            pass


def process_ai_response(response_text: str) -> Dict[str, Any]:
    """
    Main entry: parse AI response, validate per-file, and prepare injection plan.

    Returns a dict with:
    - accepted: {filename: {code, validate: (bool, message)}}
    - rejected: {filename: reason}
    - errors: list of parsing-level errors

    The caller should perform the actual file write only for accepted files.
    """
    results: Dict[str, Any] = {"accepted": {}, "rejected": {}, "errors": []}
    try:
        files = parse_ai_response_text(response_text)
    except ValueError as e:
        results["errors"].append(str(e))
        return results

    for fname, code in files.items():
        # Enforce allowed filenames
        if fname not in ALLOWED_FILENAMES:
            results["rejected"][fname] = f"Filename '{fname}' is not an allowed target"
            continue

        # Basic defensive check: ensure non-empty
        if not code or not code.strip():
            results["rejected"][fname] = "Empty code block"
            continue

        valid, message = validate_js_syntax(code)
        if valid:
            results["accepted"][fname] = {"code": code, "validate": (True, message)}
        else:
            # Reject if syntax invalid; caller may choose to present message to user
            results["rejected"][fname] = f"Syntax validation failed: {message}"

    return results


if __name__ == "__main__":
    # Quick local smoke example (do not run in production automatically)
    sample = '{"files": {"main.js":"console.log(\\\"hello\\\");","entities.js":"function foo() {"}}'
    print(process_ai_response(sample))
