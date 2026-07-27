#!/usr/bin/env bash
# Toggle the deterministic guardrail on/off.
# The guardrail is just 2 files: scripts/rm-guard-hook.sh (always present) +
# .github/hooks/deterministic-guardrail.json (absent = OFF, present = ON).
# Hooks load at CLI session start, so toggle + restart the CLI to take effect.

set -euo pipefail

HOOK_DIR=".github/hooks"
HOOK_FILE="$HOOK_DIR/deterministic-guardrail.json"
USER_HOOK_FILE="${COPILOT_HOME:-$HOME/.copilot}/hooks/aisummerlab-deterministic-guardrail.json"
COPILOT_CONFIG="${COPILOT_HOME:-$HOME/.copilot}/config.json"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

update_pretooluse_hook() {
  python3 - "$HOOK_FILE" "$1" <<'PYEOF'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
action = sys.argv[2]

if path.exists():
  data = json.loads(path.read_text())
else:
  data = {"version": 1, "hooks": {}}

hooks = data.get("hooks")
if not isinstance(hooks, dict):
  raise SystemExit("[guardrail] invalid hooks configuration: hooks must be an object")

if action == "on":
  hooks["preToolUse"] = [{
    "type": "command",
    "bash": "scripts/rm-guard-hook.sh",
    "cwd": ".",
    "timeoutSec": 10,
  }]
else:
  hooks.pop("preToolUse", None)

if not hooks:
  path.unlink(missing_ok=True)
else:
  path.write_text(json.dumps(data, indent=2) + "\n")
PYEOF
}

has_pretooluse_hook() {
  [ -f "$HOOK_FILE" ] && python3 - "$HOOK_FILE" <<'PYEOF'
import json
import sys

with open(sys.argv[1]) as file:
  data = json.load(file)
sys.exit(0 if data.get("hooks", {}).get("preToolUse") else 1)
PYEOF
}

is_repo_trusted() {
  python3 - "$COPILOT_CONFIG" "$ROOT" <<'PYEOF'
import json
import sys
from pathlib import Path

config_path = Path(sys.argv[1])
repository = Path(sys.argv[2]).resolve()

if not config_path.exists():
  raise SystemExit(1)

config_text = "\n".join(
  line for line in config_path.read_text().splitlines()
  if not line.lstrip().startswith("//")
)
data = json.loads(config_text)
for configured_path in data.get("trustedFolders", []):
  trusted = Path(configured_path).expanduser().resolve()
  if repository == trusted or repository.is_relative_to(trusted):
    raise SystemExit(0)

raise SystemExit(1)
PYEOF
}

print_trust_instructions() {
  echo "[guardrail] repository hooks cannot run until Copilot trusts: $ROOT"
  echo "[guardrail] in a Copilot CLI session, run /trust and trust the repository root"
}

cmd="${1:-status}"

case "$cmd" in
  on)
    mkdir -p "$HOOK_DIR"
    update_pretooluse_hook on
    rm -f "$USER_HOOK_FILE"
    if is_repo_trusted; then
      echo "[guardrail] ON — preToolUse hook registered at $HOOK_FILE"
    else
      echo "[guardrail] CONFIGURED, NOT ACTIVE — preToolUse hook registered at $HOOK_FILE"
      print_trust_instructions
    fi
    echo "[guardrail] start a FRESH CLI session for hooks to load"
    ;;
  off)
    if has_pretooluse_hook || [ -f "$USER_HOOK_FILE" ]; then
      update_pretooluse_hook off
      rm -f "$USER_HOOK_FILE"
      echo "[guardrail] OFF — preToolUse hook removed"
      echo "[guardrail] start a FRESH CLI session for the change to take effect"
    else
      echo "[guardrail] already OFF (no preToolUse hook found)"
    fi
    ;;
  status)
    if has_pretooluse_hook; then
      if is_repo_trusted; then
        echo "[guardrail] ON (repository hook: $HOOK_FILE)"
      else
        echo "[guardrail] CONFIGURED, NOT ACTIVE (repository is not trusted)"
        print_trust_instructions
      fi
    else
      echo "[guardrail] OFF"
    fi
    ;;
  *)
    echo "Usage: bash scripts/guardrail.sh {on|off|status}"
    exit 1
    ;;
esac
