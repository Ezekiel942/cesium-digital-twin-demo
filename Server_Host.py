# Server_Host.py
"""
Flask server for the OPENQQUANTIFY Digital Twin IDE.

Responsibilities:
- Serve the IDE frontend
- Accept AI queries WITH full IDE context (multi-file, active file, scene snapshot)
- Build indexed prompts for OpenAI
- Return structured DIFF patches per file (not full replacements)
- Perform server-side validation (dry-run checks) before responding
- Enforce physics-aware simulation guards
"""

import os
import re
import json
import difflib
from typing import Dict, List, Tuple, Any, Optional

from flask import Flask, render_template, request, jsonify, send_from_directory, abort
from dotenv import load_dotenv
from openai import OpenAI

# import routes.objects as objects_router


# -------------------------------------------------------------------
# ENV SETUP
# -------------------------------------------------------------------

# load_dotenv()
load_dotenv(override=True)

# print("OPENAI_API_KEY:", os.getenv("OPENAI_API_KEY")[:15])

CESIUM_ION_TOKEN = os.getenv("CESIUM_ION_TOKEN", "")
# OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")  # default, override via env


if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY is not set")

client = OpenAI(api_key=OPENAI_API_KEY)


# -------------------------------------------------------------------
# APP SETUP
# -------------------------------------------------------------------

app = Flask(__name__, static_folder="static", template_folder="templates")


# -------------------------------------------------------------------
# CONSTANTS / GUARDS
# -------------------------------------------------------------------

FORBIDDEN_JS_PATTERNS = [
    r"\beval\s*\(",
    r"\bnew\s+Function\s*\(",
    r"\bFunction\s*\(",
    r"\bwindow\.",
    r"\bdocument\.",
    r"\blocalStorage\b",
    r"\bsessionStorage\b",
    r"\bXMLHttpRequest\b",
    r"\bfetch\s*\(",
    r"\bWebSocket\b",
    r"\bimport\s*\(",
    r"\brequire\s*\(",
    r"\.innerHTML\b",
]

# Physics / simulation guard heuristics
PHYSICS_RISKY_PATTERNS = [
    r"while\s*\(\s*true\s*\)",
    r"for\s*\(\s*;\s*;\s*\)",
    r"setInterval\s*\(\s*[^,]+,\s*(0|1|2|3|4|5|6|7|8|9)\s*\)",  # ultra-fast interval
    r"setTimeout\s*\(\s*[^,]+,\s*(0|1|2|3|4|5|6|7|8|9)\s*\)",   # ultra-fast timeout
]

# Cesium clock multiplier guard (too high will melt browsers)
MAX_CLOCK_MULTIPLIER = 200.0

# Limit output size to avoid megabytes of patch text
MAX_PATCH_CHARS = 80_000

# -------------------------------------------------------------------
# UTILS: IDE CONTEXT + INDEXING
# -------------------------------------------------------------------

def index_functions(code: str) -> List[str]:
    """Extract function names for lightweight indexing."""
    return re.findall(r"function\s+([a-zA-Z0-9_]+)\s*\(", code)


def normalize_ide_payload(payload: dict) -> dict:
    """
    Expected frontend payload schema:

    {
      "user_prompt": "...",
      "ide": {
         "current_file": "main.js",
         "files": { "main.js": "...", "scene.js": "...", ... },
         "scene": { ... optional snapshot ... }
      }
    }
    """
    ide = payload.get("ide") or {}
    files = ide.get("files") or {}

    # Hard safety: only allow str->str
    cleaned_files: Dict[str, str] = {}
    for k, v in files.items():
        if isinstance(k, str) and isinstance(v, str):
            cleaned_files[k] = v

    ide["files"] = cleaned_files
    ide["current_file"] = str(ide.get("current_file") or "main.js")

    scene = ide.get("scene")
    if scene is None:
        ide["scene"] = {}
    elif not isinstance(scene, dict):
        ide["scene"] = {}

    payload["ide"] = ide
    return payload


def build_ai_system_prompt(ide: dict) -> str:
    """
    Build deterministic system prompt.
    IMPORTANT: We instruct the model to output JSON ONLY with patch operations.
    """
    files: Dict[str, str] = ide.get("files", {})
    current_file: str = ide.get("current_file", "main.js")
    scene_state = ide.get("scene", {})

    function_index = {fname: index_functions(content) for fname, content in files.items()}

    file_blocks = []
    for fname, content in files.items():
        file_blocks.append(f"\n### FILE: {fname}\n{content}")

    # JSON output contract (the model MUST follow)
    # patches: array of {file, op, diff} where diff is unified diff from original->new for that file
    # message: short assistant text
    # safety: optional warnings
    return f"""
You are a senior CesiumJS simulation engineer working inside a live Digital Twin IDE.

Your output MUST be a single JSON object and nothing else.
No markdown. No code blocks. No prose outside JSON.

You have these rules:
- Only produce patches to existing project files.
- Do not output full-file replacements unless absolutely necessary.
- Never use eval, Function, window, document, fetch, WebSocket, localStorage.
- Prefer existing helpers/functions when possible.
- Keep changes minimal and well-scoped.
- Any physics or time-based simulation must be safe for browsers:
  - No infinite loops.
  - No ultra-fast timers (< 16ms).
  - No Cesium clock multiplier > {MAX_CLOCK_MULTIPLIER}.
  - Prefer viewer.clock.onTick for animation with guardable logic.

ACTIVE FILE: {current_file}

AVAILABLE FILES:
{json.dumps(list(files.keys()), indent=2)}

FUNCTION INDEX:
{json.dumps(function_index, indent=2)}

SCENE STATE (may be empty):
{json.dumps(scene_state, indent=2)}

PROJECT CODE:
{''.join(file_blocks)}

OUTPUT JSON SCHEMA (strict):
{{
  "message": "short helpful explanation of what you changed",
  "patches": [
    {{
      "file": "main.js",
      "op": "patch",
      "diff": "unified diff text that applies cleanly to the current file content"
    }}
  ],
  "suggested_actions": {{
    "run_after_apply": true|false,
    "focus_file": "main.js"
  }},
  "safety": {{
    "warnings": ["..."],
    "blocked": false
  }}
}}
""".strip()


# -------------------------------------------------------------------
# UTILS: VALIDATION / DRY-RUN CHECKS
# -------------------------------------------------------------------

def scan_forbidden_patterns(text: str) -> List[str]:
    hits = []
    for pat in FORBIDDEN_JS_PATTERNS:
        if re.search(pat, text, flags=re.IGNORECASE | re.MULTILINE):
            hits.append(pat)
    return hits


def scan_physics_risks(text: str) -> List[str]:
    hits = []
    for pat in PHYSICS_RISKY_PATTERNS:
        if re.search(pat, text, flags=re.IGNORECASE | re.MULTILINE):
            hits.append(pat)

    # clock.multiplier guard (heuristic)
    # catches: viewer.clock.multiplier = 10000;
    m = re.findall(r"clock\.multiplier\s*=\s*([0-9]+(?:\.[0-9]+)?)", text, flags=re.IGNORECASE)
    for val in m:
        try:
            f = float(val)
            if f > MAX_CLOCK_MULTIPLIER:
                hits.append(f"clock.multiplier too high: {f} > {MAX_CLOCK_MULTIPLIER}")
        except Exception:
            pass

    return hits


def apply_unified_diff(original: str, unified_diff_text: str) -> Tuple[bool, str]:
    """
    Apply a unified diff to original using a simple strategy:
    - We use difflib.restore style is not for unified diffs.
    - Instead, we implement a pragmatic patcher:
      - Parse unified diff hunks and apply line-based edits.
    This is not a full GNU patch implementation, but works well for model-generated diffs
    when they match exact context.

    Returns: (ok, new_text_or_error)
    """
    try:
        diff_lines = unified_diff_text.splitlines()
        # Remove possible leading/trailing noise
        # Must contain --- and +++ and @@ hunks
        if not any(l.startswith("@@") for l in diff_lines):
            return False, "Diff missing hunks (@@ ... @@)."

        orig_lines = original.splitlines()
        out_lines = []
        i = 0  # index into orig_lines

        # We locate hunks and apply
        h = 0
        while h < len(diff_lines):
            line = diff_lines[h]
            if line.startswith("---") or line.startswith("+++"):
                h += 1
                continue

            if not line.startswith("@@"):
                h += 1
                continue

            # Parse hunk header: @@ -l,s +l,s @@
            m = re.match(r"@@\s*-(\d+)(?:,(\d+))?\s+\+(\d+)(?:,(\d+))?\s*@@", line)
            if not m:
                return False, f"Invalid hunk header: {line}"

            old_start = int(m.group(1))
            # old_count = int(m.group(2) or "1")
            # new_start = int(m.group(3))
            # new_count = int(m.group(4) or "1")

            # Copy unchanged lines up to hunk start (1-based in diff)
            target_i = old_start - 1
            if target_i < i:
                # overlapping hunks or inconsistent diff
                return False, "Overlapping or inconsistent hunk positions."
            out_lines.extend(orig_lines[i:target_i])
            i = target_i

            # Apply hunk lines until next hunk header or EOF
            h += 1
            while h < len(diff_lines) and not diff_lines[h].startswith("@@"):
                dl = diff_lines[h]
                if dl.startswith("---") or dl.startswith("+++"):
                    h += 1
                    continue
                if dl.startswith(" "):
                    # context line must match
                    ctx = dl[1:]
                    if i >= len(orig_lines) or orig_lines[i] != ctx:
                        return False, f"Context mismatch applying diff at line {i+1}."
                    out_lines.append(orig_lines[i])
                    i += 1
                elif dl.startswith("-"):
                    # removal line must match
                    rem = dl[1:]
                    if i >= len(orig_lines) or orig_lines[i] != rem:
                        return False, f"Removal mismatch applying diff at line {i+1}."
                    i += 1
                elif dl.startswith("+"):
                    out_lines.append(dl[1:])
                else:
                    # unknown line type
                    return False, f"Unknown diff line: {dl}"
                h += 1

        # Copy remaining lines
        out_lines.extend(orig_lines[i:])
        return True, "\n".join(out_lines) + ("\n" if original.endswith("\n") else "")

    except Exception as e:
        return False, f"Exception applying diff: {str(e)}"


def validate_and_simulate_patchset(files: Dict[str, str], patches: List[dict]) -> Tuple[bool, Dict[str, str], List[str], List[str]]:
    """
    Dry-run validation:
    - Ensure patches refer to known files
    - Apply patches to produce new_files
    - Scan for forbidden patterns and physics risks on the patched outputs
    Returns:
      ok, new_files, warnings, errors
    """
    warnings: List[str] = []
    errors: List[str] = []

    new_files = dict(files)

    for p in patches:
        fname = p.get("file")
        op = p.get("op")
        diff_text = p.get("diff")

        if not isinstance(fname, str) or not fname:
            errors.append("Patch missing valid 'file'.")
            continue
        if fname not in new_files:
            errors.append(f"Patch refers to unknown file: {fname}")
            continue
        if op != "patch":
            errors.append(f"Unsupported patch op '{op}' for file {fname}. Only 'patch' allowed.")
            continue
        if not isinstance(diff_text, str) or not diff_text.strip():
            errors.append(f"Patch for {fname} missing diff text.")
            continue

        ok, patched_or_err = apply_unified_diff(new_files[fname], diff_text)
        if not ok:
            errors.append(f"Failed to apply patch for {fname}: {patched_or_err}")
            continue

        # Apply
        new_files[fname] = patched_or_err

        # Guard scans
        forbidden = scan_forbidden_patterns(new_files[fname])
        if forbidden:
            errors.append(f"Forbidden patterns in patched {fname}: {forbidden}")

        physics_risks = scan_physics_risks(new_files[fname])
        if physics_risks:
            # Not always fatal, but some are severe
            warnings.append(f"Physics/simulation risks in {fname}: {physics_risks}")

    ok_final = (len(errors) == 0)

    # Also scan concatenated project for forbidden patterns (cross-file)
    joined = "\n\n".join(new_files.values())
    forbidden_all = scan_forbidden_patterns(joined)
    if forbidden_all:
        ok_final = False
        errors.append(f"Forbidden patterns found in project after patch: {forbidden_all}")

    return ok_final, new_files, warnings, errors


def safe_json_loads(text: str) -> Tuple[bool, Any, str]:
    try:
        obj = json.loads(text)
        return True, obj, ""
    except Exception as e:
        return False, None, str(e)


def compute_unified_diff(original: str, updated: str, filename: str) -> str:
    """
    Helper: If you ever decide to fallback to full content, we can compute diffs ourselves.
    Not used directly for model output, but can be useful if you switch strategies.
    """
    orig_lines = original.splitlines(keepends=False)
    upd_lines = updated.splitlines(keepends=False)
    diff = difflib.unified_diff(
        orig_lines,
        upd_lines,
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
        lineterm=""
    )
    return "\n".join(diff)


# -------------------------------------------------------------------
# ROUTES
# -------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("digital_twin.html", cesium_ion_token=CESIUM_ION_TOKEN)
    

@app.route("/ai_query", methods=["POST"])
def ai_query():
    try:
        payload = request.get_json(silent=True)
        if not payload:
            return jsonify({"success": False, "error": "Invalid JSON payload"}), 400

        payload = normalize_ide_payload(payload)

        user_prompt = payload.get("user_prompt")
        if not isinstance(user_prompt, str) or not user_prompt.strip():
            return jsonify({"success": False, "error": "Missing user_prompt"}), 400

        ide = payload.get("ide", {})
        files = ide.get("files", {})
        if not isinstance(files, dict) or not files:
            return jsonify({
                "success": False,
                "error": "Missing ide.files (multi-file context required)"
            }), 400

        system_prompt = build_ai_system_prompt(ide)

        response = client.responses.create(
            model=OPENAI_MODEL,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.15,
            max_output_tokens=1100,
        )

        raw = response.output_text or ""
        ok, obj, err = safe_json_loads(raw)

        if not ok:
            return jsonify({
                "success": False,
                "error": f"AI returned invalid JSON: {err}",
                "raw": raw[:2000]
            }), 200

        patches = obj.get("patches", [])
        message = obj.get("message", "")
        suggested_actions = obj.get("suggested_actions", {}) or {}
        safety = obj.get("safety", {}) or {}

        if not isinstance(patches, list):
            return jsonify({
                "success": False,
                "error": "AI JSON missing 'patches' array",
                "raw": obj
            }), 200

        ok_apply, new_files, warnings, errors = validate_and_simulate_patchset(files, patches)

        if not ok_apply:
            return jsonify({
                "success": True,
                "message": message or "Changes blocked by safety validation.",
                "patches": [],
                "suggested_actions": {"run_after_apply": False},
                "safety": {"warnings": warnings, "blocked": True, "errors": errors}
            }), 200

        return jsonify({
            "success": True,
            "message": message or "Patches ready.",
            "patches": patches,
            "suggested_actions": suggested_actions,
            "safety": {"warnings": warnings, "blocked": False}
        }), 200

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500



@app.route("/health")
def health():
    return jsonify({"status": "ok", "ai": True, "model": OPENAI_MODEL})


# Optional static passthroughs
@app.route("/physics/<path:filename>")
def serve_physics(filename):
    base = os.path.join(os.getcwd(), "physics")
    if not os.path.exists(os.path.join(base, filename)):
        abort(404)
    return send_from_directory(base, filename)


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    host = os.getenv("HOST", "127.0.0.1")
    print(f"Starting server on http://{host}:{port}")
    app.run(host=host, port=port, debug=True)
