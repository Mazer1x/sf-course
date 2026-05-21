#!/bin/bash
#
# rollback.sh — откат сайта на один шаг назад
#
# Использование: rollback.sh <slug>
# Пример:        rollback.sh barbershop-lysinka-29a7160d
#
# Exit codes:
#   0  — успех (stdout: JSON)
#   1  — общая ошибка
#   2  — заблокировано (генерация или деплой в процессе)
#   3  — первый коммит, откатиться невозможно
#  10  — деплой после отката завершился ошибкой
#  11  — таймаут деплоя
#

set -euo pipefail

SITE_PATH="${1:?Usage: rollback.sh <slug>}"

source "$(dirname "$0")/rollback_common.sh"

validate_site_path "$SITE_PATH"
derive_paths "$SITE_PATH"

OLD_HEAD=""
OLD_POINTER=""
NEW_COMMIT=""
STACK_APPENDED=false

cleanup() {
  local exit_code=$?
  if (( exit_code != 0 )); then
    if [[ -n "$NEW_COMMIT" && -n "$OLD_HEAD" ]]; then
      git -C "$REPO_ROOT" update-ref refs/heads/main "$OLD_HEAD" 2>/dev/null || true
    fi
    if [[ -n "$OLD_POINTER" ]]; then
      git -C "$REPO_ROOT" tag -f "$POINTER_TAG" "$OLD_POINTER" >/dev/null 2>&1 || true
    fi
    if $STACK_APPENDED; then
      sed -i '$ d' "$FORWARD_STACK" 2>/dev/null || true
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

OLD_HEAD=$(git -C "$REPO_ROOT" rev-parse refs/heads/main)
OLD_POINTER=$(read_pointer)

PARENT_SHA=$(git -C "$REPO_ROOT" rev-parse "${OLD_POINTER}^" 2>/dev/null) || {
  json_error "FIRST_COMMIT" "Cannot go back: already at the first commit"
  exit 3
}

# Тегируем текущий образ по SHA до отката (Docker cache)
# Если deploy_single.sh его ещё не тегировал — тегируем сейчас
IMAGE_NAME="deploy-${SITE_PATH}"
if docker image inspect "${IMAGE_NAME}:latest" >/dev/null 2>&1; then
  docker tag "${IMAGE_NAME}:latest" "${IMAGE_NAME}:${OLD_POINTER}" 2>/dev/null || true
fi

PARENT_TREE=$(git -C "$REPO_ROOT" rev-parse "${PARENT_SHA}^{tree}")
PARENT_SHORT=$(git -C "$REPO_ROOT" rev-parse --short "$PARENT_SHA")
NEW_COMMIT=$(
  GIT_AUTHOR_NAME="Deploy Bot" \
  GIT_AUTHOR_EMAIL="bot@automatoria.ru" \
  GIT_COMMITTER_NAME="Deploy Bot" \
  GIT_COMMITTER_EMAIL="bot@automatoria.ru" \
  git -C "$REPO_ROOT" commit-tree "$PARENT_TREE" \
    -p "$OLD_HEAD" \
    -m "rollback: revert to ${PARENT_SHORT}"
)

git -C "$REPO_ROOT" update-ref refs/heads/main "$NEW_COMMIT"

echo "$OLD_POINTER" >> "$FORWARD_STACK"
STACK_APPENDED=true

git -C "$REPO_ROOT" tag -f "$POINTER_TAG" "$PARENT_SHA" >/dev/null 2>&1

# Передаём target SHA для использования Docker-кэша в deploy_single.sh
TARGET_SHA="$PARENT_SHA" trigger_redeploy

DEPLOY_URL="https://${DOMAIN}/${SITE_PATH}/"
json_ok \
  "pointer"  "$PARENT_SHA" \
  "commit"   "$NEW_COMMIT" \
  "url"      "$DEPLOY_URL"
