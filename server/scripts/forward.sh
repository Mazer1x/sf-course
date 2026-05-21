#!/bin/bash
#
# forward.sh — движение вперёд по истории (отмена последнего rollback)
#
# Использование: forward.sh <slug>
# Пример:        forward.sh barbershop-lysinka-29a7160d
#
# Exit codes:
#   0  — успех (stdout: JSON)
#   1  — общая ошибка
#   2  — заблокировано (генерация или деплой в процессе)
#   4  — стек пуст (некуда идти вперёд)
#   5  — HEAD не является rollback-коммитом
#  10  — деплой завершился ошибкой
#  11  — таймаут деплоя
#

set -euo pipefail

SITE_PATH="${1:?Usage: forward.sh <slug>}"

source "$(dirname "$0")/rollback_common.sh"

validate_site_path "$SITE_PATH"
derive_paths "$SITE_PATH"

OLD_HEAD=""
OLD_POINTER=""
FORWARD_SHA=""
STACK_POPPED=false

cleanup() {
  local exit_code=$?
  if (( exit_code != 0 )); then
    if [[ -n "$OLD_HEAD" ]]; then
      git -C "$REPO_ROOT" update-ref refs/heads/main "$OLD_HEAD" 2>/dev/null || true
    fi
    if [[ -n "$OLD_POINTER" ]]; then
      git -C "$REPO_ROOT" tag -f "$POINTER_TAG" "$OLD_POINTER" >/dev/null 2>&1 || true
    fi
    if $STACK_POPPED && [[ -n "$FORWARD_SHA" ]]; then
      echo "$FORWARD_SHA" >> "$FORWARD_STACK" 2>/dev/null || true
    fi
  fi
}
trap cleanup EXIT

if [[ ! -d "$REPO_ROOT" ]]; then
  json_error "NOT_FOUND" "Repository not found: ${REPO_ROOT}"
  exit 1
fi

check_generate_lock

exec 9>"$MUTEX_FILE"
flock -n 9 || {
  json_error "LOCKED" "Another rollback/forward is already in progress for ${SITE_PATH}"
  exit 2
}

if [[ ! -s "$FORWARD_STACK" ]]; then
  json_error "STACK_EMPTY" "Nothing to go forward to"
  exit 4
fi

HEAD_SUBJECT=$(git -C "$REPO_ROOT" log -1 --format="%s" refs/heads/main)
if [[ "$HEAD_SUBJECT" != rollback:* ]]; then
  json_error "NOT_ROLLBACK" "Current HEAD is not a rollback commit, cannot go forward"
  exit 5
fi

OLD_HEAD=$(git -C "$REPO_ROOT" rev-parse refs/heads/main)
OLD_POINTER=$(read_pointer)
FORWARD_SHA=$(tail -1 "$FORWARD_STACK")

if ! [[ "$FORWARD_SHA" =~ ^[0-9a-f]{40}$ ]]; then
  json_error "STACK_CORRUPT" "Forward stack contains invalid SHA: '${FORWARD_SHA}'"
  exit 1
fi

sed -i '$ d' "$FORWARD_STACK"
STACK_POPPED=true

PREV_HEAD=$(git -C "$REPO_ROOT" rev-parse "${OLD_HEAD}^")
git -C "$REPO_ROOT" update-ref refs/heads/main "$PREV_HEAD"
git -C "$REPO_ROOT" tag -f "$POINTER_TAG" "$FORWARD_SHA" >/dev/null 2>&1

# Передаём target SHA для Docker-кэша
TARGET_SHA="$FORWARD_SHA" trigger_redeploy

DEPLOY_URL="https://${DOMAIN}/${SITE_PATH}/"
json_ok \
  "pointer"  "$FORWARD_SHA" \
  "commit"   "$PREV_HEAD" \
  "url"      "$DEPLOY_URL"
