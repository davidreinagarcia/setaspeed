"""Unica puerta al agente. Sirve Claude Code, Codex o cualquier CLI (athlete.toml, [agent]).
Lo fijo va en `system` y lo que cambia en `prompt`. Sin memoria, herramientas ni skills: el coach solo necesita texto."""
import json
import os
import subprocess
import tempfile
from collections import defaultdict
from datetime import datetime

import config

LOG = config.LOGS / "agent_usage.jsonl"
CLEAN = {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1"}


def _run(args, stdin, timeout, cwd):
    p = subprocess.run(args, input=stdin, capture_output=True, text=True, timeout=timeout, env=os.environ | CLEAN, cwd=cwd)
    if p.returncode:
        raise RuntimeError(f"el agente ha fallado ({p.returncode}): {(p.stderr or p.stdout)[-300:]}")
    return p.stdout.strip()


def ask(prompt, system, kind, timeout=300, effort=None):
    prompt, system = config.personalize(prompt), config.personalize(system)
    model = config.AGENT_MODEL
    with tempfile.TemporaryDirectory() as tmp:  # carpeta vacia: ningun CLAUDE.md ni AGENTS.md se cuela
        if config.AGENT_PRESET == "claude":
            out = json.loads(_run(["claude", "-p", "--output-format", "json", "--tools", "", "--system-prompt", system, "--setting-sources", "",
                                   "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands", "--no-session-persistence"]
                                  + (["--effort", effort] if effort else []) + (["--model", model] if model else []), prompt, timeout, tmp))
            _note(kind, out)
            return (out.get("result") or "").strip()
        both = f"{system}\n\n---\n\n{prompt}"
        if config.AGENT_PRESET == "codex":
            last = os.path.join(tmp, "last.txt")
            _run(["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only", "-o", last] + (["-m", model] if model else []) + ["-"], both, timeout, tmp)
            with open(last) as f:
                return f.read().strip()
        if not config.AGENT_COMMAND:
            raise RuntimeError("preset custom sin command en athlete.toml")
        return _run(config.AGENT_COMMAND, both, timeout, tmp)


def _note(kind, out):
    try:
        u = out.get("usage") or {}
        with open(LOG, "a") as f:
            f.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "kind": kind, "new": (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0),
                                "cached": u.get("cache_read_input_tokens") or 0, "out": u.get("output_tokens") or 0, "usd": round(out.get("total_cost_usd") or 0, 4)}) + "\n")
    except (OSError, TypeError, ValueError):
        pass  # apuntar el gasto nunca tumba una respuesta


if __name__ == "__main__":
    t = defaultdict(lambda: [0, 0.0])
    for ln in open(LOG):
        r = json.loads(ln)
        for k in (r["kind"], "TOTAL"):
            t[k] = [t[k][0] + 1, t[k][1] + r["usd"]]
    for k, v in sorted(t.items(), key=lambda x: x[1][1]):
        print(f"{k:12}{v[0]:6}  {v[1]:.3f} $")
