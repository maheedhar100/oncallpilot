"""run_analysis: execute small analysis snippets in a sandboxed subprocess.

Sandbox layers: (1) AST allow-list rejects imports outside math/statistics/json, dunder access and
dangerous builtins; (2) the code runs in a separate `python -I -S` process with a restricted builtins
dict, no inherited env, and a hard wall-clock timeout; (3) input data is passed as JSON only.
The snippet reads `data` and must assign `result` (JSON-serialisable).
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys

from app.tools.registry import ToolError, register

ALLOWED_IMPORTS = {"math", "statistics", "json"}
BANNED_NAMES = {"open", "exec", "eval", "compile", "__import__", "getattr", "setattr", "delattr", "globals",
                "locals", "vars", "input", "breakpoint", "help", "exit", "quit", "memoryview", "type", "object"}

_RUNNER = r'''
import sys, json, math, statistics
payload = json.loads(sys.stdin.read())
safe = {n: __builtins__.__dict__[n] if hasattr(__builtins__, "__dict__") else __builtins__[n] for n in
        ["abs","all","any","bool","dict","enumerate","filter","float","int","isinstance","len","list","map","max",
         "min","print","range","reversed","round","set","sorted","str","sum","tuple","zip","ValueError","Exception"]}
def _imp(name, *a, **k):
    if name not in ("math", "statistics", "json"):
        raise ImportError("import of %s not allowed" % name)
    return {"math": math, "statistics": statistics, "json": json}[name]
safe["__import__"] = _imp
g = {"__builtins__": safe, "data": payload["data"], "math": math, "statistics": statistics}
import io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    exec(compile(payload["code"], "<analysis>", "exec"), g)
print(json.dumps({"result": g.get("result"), "stdout": buf.getvalue()[-2000:]}, default=str))
'''


def validate(code: str) -> None:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise ToolError("bad_request", f"syntax error: {e}")
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for m in mods:
                if m.split(".")[0] not in ALLOWED_IMPORTS:
                    raise ToolError("sandbox_violation", f"import of '{m}' is not allowed")
        elif isinstance(node, ast.Name) and (node.id in BANNED_NAMES or node.id.startswith("__")):
            raise ToolError("sandbox_violation", f"use of '{node.id}' is not allowed")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise ToolError("sandbox_violation", f"access to '{node.attr}' is not allowed")
        elif isinstance(node, (ast.Global, ast.Nonlocal, ast.AsyncFunctionDef, ast.Await)):
            raise ToolError("sandbox_violation", f"{type(node).__name__} not allowed")


@register("run_analysis", "Run a sandboxed Python snippet over JSON data; assign `result`.", timeout_s=8, retries=0)
def run_analysis(code: str, data: dict | list | None = None, timeout_s: float = 5.0) -> dict:
    validate(code)
    payload = json.dumps({"code": code, "data": data})
    try:
        p = subprocess.run([sys.executable, "-I", "-S", "-c", _RUNNER], input=payload, capture_output=True,
                           text=True, timeout=timeout_s, env={"SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")})
    except subprocess.TimeoutExpired:
        raise ToolError("timeout", f"analysis exceeded {timeout_s}s", retryable=False)
    if p.returncode != 0:
        err = (p.stderr or "").strip().splitlines()
        raise ToolError("analysis_error", err[-1] if err else "analysis failed", retryable=False)
    return json.loads(p.stdout.strip().splitlines()[-1])


# Reusable snippets used by the Investigator
ONSET_SNIPPET = """
pts = data["points"]
base = data["baseline"]
direction = data.get("direction", "above")
thr = data["threshold"]
onset = None
for i, p in enumerate(pts):
    bad = p["v"] > thr if direction == "above" else p["v"] < thr
    if bad and all((q["v"] > thr if direction == "above" else q["v"] < thr) for q in pts[i:i+3]):
        onset = i
        break
if onset is None:
    result = {"onset_index": None, "onset_t": None}
else:
    # walk back to where the series first left its healthy band (ramp start)
    j = onset
    band = abs(base) * 0.12 + 0.5
    while j > 0 and abs(pts[j-1]["v"] - base) > band:
        j -= 1
    result = {"onset_index": j, "onset_t": pts[j]["t"], "minutes_before_now": len(pts) - 1 - j,
              "peak": max(p["v"] for p in pts), "latest": pts[-1]["v"], "baseline": base}
"""

RATIO_SNIPPET = """
pts = data["points"]
base = data["baseline"]
recent = [p["v"] for p in pts[-5:]]
avg = sum(recent) / len(recent)
result = {"recent_avg": round(avg, 2), "baseline": base, "ratio": round(avg / base, 2) if base else None}
"""
