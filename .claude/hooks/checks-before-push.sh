#!/usr/bin/env bash
# PreToolUse hook for the Bash tool.
#
# CLAUDE.md says lint, format check and tests must pass before a pull request
# is opened or updated. An instruction is advisory; this makes it hold. When
# the command about to run pushes a branch or opens a pull request, run the
# three checks first and block the command (exit 2) if any of them fails.
#
# Every other command passes straight through.
set -u

command=$(python3 -c 'import json, sys; print(json.load(sys.stdin).get("tool_input", {}).get("command", ""))' 2>/dev/null) || exit 0

# Match any git invocation that pushes, including forms with options between
# the two words such as `git -C dir push` or `git -c key=value push`. A looser
# match only costs an extra run of the checks. A push made from inside a
# script is still not seen here; CI is the gate for that.
if ! printf '%s' "$command" | grep -Eq '(^|[^[:alnum:]_-])git([[:space:]]+[^[:space:];|&]+)*[[:space:]]+push([[:space:]]|$)|gh pr create|/pulls([[:space:]]|$)'; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

failed=""
run() {
  local name=$1
  shift
  if ! output=$("$@" 2>&1); then
    failed="$failed $name"
    printf '\n--- %s failed ---\n%s\n' "$name" "$(printf '%s' "$output" | tail -n 25)" >&2
  fi
}

run "lint" uv run ruff check .
run "format-check" uv run ruff format --check .
run "tests" uv run pytest -q

if [ -n "$failed" ]; then
  echo "Blocked: fix these before pushing or opening a pull request:$failed" >&2
  exit 2
fi
exit 0
