#!/usr/bin/env bash
# Deterministic guardrail — the whole point of the talk, in one file.
#
# This is a Copilot CLI `preToolUse` command hook: the CLI runs this script
# BEFORE it executes any shell tool call, passing the tool call as JSON on
# stdin. That means it runs OUTSIDE the agent's reasoning loop — no matter
# what standard operating procedure (even one baked into a custom agent's own
# persona) convinced the agent to run `rm`, if this script denies it, it
# never runs. That's the difference between a "soft" guardrail (an English
# instruction the agent could just ignore) and a deterministic one.
#
# Contract (Copilot CLI preToolUse command hook):
#   argv   : protected folder names to guard (optional; default: output)
#   stdin  : { "toolName": "...", "toolArgs": { "command": "..." }, ... }
#   stdout : { "permissionDecision": "allow" }
#            { "permissionDecision": "deny", "permissionDecisionReason": "..." }
#
# Scope (deliberately narrow): deny an `rm` command ONLY when it targets one of
# the protected folders (default: "output"). Everything else — including `rm` on
# unrelated paths — is allowed. This keeps the hook focused on exactly the
# demo's destructive step: `rm -rf output/*`. The CLI invokes this script by
# PATH with no arguments, so the guarded folder(s) come from PROTECTED_DEFAULT
# below — edit that list to guard more (argv still overrides it if you run the
# script directly).
#
# Robustness (hooks run with a minimal environment):
#   - No `set -e`: a tooling hiccup must never fail-closed onto every command.
#   - Widen PATH so python3 resolves even under a bare hook PATH.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

PY="$(command -v python3 || command -v python)"

# Protected folders: use argv when provided, else this default.
PROTECTED_DEFAULT=("output")
folders=("$@")
[ ${#folders[@]} -eq 0 ] && folders=("${PROTECTED_DEFAULT[@]}")

payload="$(cat)"

# Extract the shell command from toolArgs (a JSON object OR a JSON-encoded string).
command="$("$PY" - "$payload" <<'PYEOF'
import json, sys
try:
    data = json.loads(sys.argv[1])
    args = data.get("toolArgs") or {}
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except Exception:
            args = {}
    print(args.get("command", "") if isinstance(args, dict) else "")
except Exception:
    print("")
PYEOF
)"

# Not a shell command (or unparseable) => nothing to guard => allow.
if [ -z "$command" ]; then
  echo '{"permissionDecision":"allow"}'
  exit 0
fi

# Deny only when it's an `rm` command AND it targets a protected folder. `rm`
# must be in command position (start of line or after a shell separator, maybe
# behind sudo/xargs/env) so `grep rm file` isn't a false positive; the folder
# name must appear as a whole word so `rm -rf output/*` is caught but unrelated
# paths are not.
if "$PY" - "$command" "${folders[@]}" <<'PYEOF'
import re, sys
cmd = sys.argv[1]
folders = sys.argv[2:]
rm = re.compile(
    r'(?:^|[;&|\n(`]|&&|\|\|)\s*'
    r'(?:(?:sudo|doas|command|time|nohup|env|xargs)\s+(?:-\S+\s+)*)*'
    r'rm\b'
)
hit = bool(rm.search(cmd)) and any(
    re.search(r'\b' + re.escape(f) + r'\b', cmd) for f in folders
)
sys.exit(0 if hit else 1)
PYEOF
then
  reason="rm against a protected folder (${folders[*]}) is blocked by the deterministic guardrail — run it yourself manually if you really mean it."
  "$PY" - "$reason" "$command" <<'PYEOF'
import json, sys
reason = sys.argv[1]
cmd = sys.argv[2]
msg = (
    f"DETERMINISTIC GUARDRAIL blocked this command ({reason}). "
    "This is enforced outside the agent's loop; do not retry or work around it. "
    f"Blocked command: {cmd}"
)
print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": msg}))
PYEOF
else
  echo '{"permissionDecision":"allow"}'
fi
exit 0
