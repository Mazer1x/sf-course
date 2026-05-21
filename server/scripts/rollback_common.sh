#!/bin/bash
#
# rollback_common.sh — общие функции для rollback.sh и forward.sh
# Подключается через: source "$(dirname "$0")/rollback_common.sh"
#
# Отличие от оригинала: site_path — плоский slug (напр. barbershop-lysinka-29a7160d),
# а не login/N.
#

REDIS_HOST="${REDIS_HOST:-127.0.0.1}"
REDIS_PORT="${REDIS_PORT:-6379}"
DEPLOY_TIMEOUT="${DEPLOY_TIMEOUT:-300}"
DOMAIN="${DOMAIN:-automatoria.ru}"
GIT_BASE="${GIT_BASE:-/var/git/sites}"
SITES_BASE="${SITES_BASE:-/opt/deploy}"
SCRIPTS_DIR="${SCRIPTS_DIR:-/opt/deploy_api/scripts}"

# ── Вывод ─────────────────────────────────────────────────────────────────────

json_ok() {
  # json_ok key1 val1 key2 val2 ...
  local pairs=""
  while [[ $# -ge 2 ]]; do
    local k="$1" v="$2"; shift 2
    pairs="${pairs}\"${k}\":\"${v}\","
  done
  pairs="${pairs%,}"
  echo "{\"success\":true,${pairs}}"
}

json_error() {
  local code="$1" msg="$2"
  echo "{\"success\":false,\"error\":{\"code\":\"${code}\",\"message\":\"${msg}\"}}"
}

# ── Валидация ─────────────────────────────────────────────────────────────────
# site_path — плоский slug: только буквы, цифры, дефис, подчёркивание.
# Примеры: barbershop-lysinka-29a7160d, my_site-abc123

validate_site_path() {
  local site_path="$1"
  if [[ -z "$site_path" ]] || ! [[ "$site_path" =~ ^[a-zA-Z0-9_-]+$ ]]; then
    json_error "INVALID_SITE_PATH" "Invalid site_path format: '${site_path}'"
    exit 1
  fi
}

derive_paths() {
  local site_path="$1"
  SITE_PATH="$site_path"
  REPO_ROOT="${GIT_BASE}/${SITE_PATH}.git"
  WORK_TREE="${SITES_BASE}/${SITE_PATH}"
  FORWARD_STACK="${REPO_ROOT}/rollback-forward-stack"
  MUTEX_FILE="${REPO_ROOT}/rollback.lock"
  POINTER_TAG="rollback-pointer/${SITE_PATH}"
  GENERATE_LOCK_TAG="generate-lock/${SITE_PATH}"
}

# ── Generation lock ───────────────────────────────────────────────────────────
# Тег generate-lock/<site_path> ставится генератором перед началом правки.
# Пока тег есть — откат запрещён.

check_generate_lock() {
  if git -C "$REPO_ROOT" rev-parse "$GENERATE_LOCK_TAG" >/dev/null 2>&1; then
    json_error "GENERATION_IN_PROGRESS" "Generation is running for ${SITE_PATH}, commit history cannot be changed"
    exit 2
  fi
}

# ── Pointer ───────────────────────────────────────────────────────────────────

read_pointer() {
  if git -C "$REPO_ROOT" rev-parse "$POINTER_TAG" >/dev/null 2>&1; then
    git -C "$REPO_ROOT" rev-parse "$POINTER_TAG"
  else
    git -C "$REPO_ROOT" rev-parse refs/heads/main
  fi
}

# ── Redeploy с Docker-кэшем ───────────────────────────────────────────────────
# TARGET_SHA — опциональный SHA коммита для которого нужно восстановить сайт.
# Если образ deploy-<slug>:<TARGET_SHA> уже собран — docker build пропускается.

inject_base_path() {
  local work_tree="$1" site_path="$2"
  local site_base="/${site_path}/"

  # Check for custom domain (site_base becomes "/" if domain file exists)
  if [[ -f "${work_tree}/domain" ]]; then
    local custom_domain
    custom_domain=$(head -n1 "${work_tree}/domain" 2>/dev/null | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' || true)
    [[ -n "$custom_domain" ]] && site_base="/"
  fi

  local cfg=""
  if [[ -f "${work_tree}/astro.config.mjs" ]]; then
    cfg="${work_tree}/astro.config.mjs"
  elif [[ -f "${work_tree}/astro.config.ts" ]]; then
    cfg="${work_tree}/astro.config.ts"
  fi

  [[ -z "$cfg" ]] && return 0

  if grep -q "base:" "$cfg" 2>/dev/null; then
    sed -i "s|base:.*|base: '${site_base}',|g" "$cfg" 2>/dev/null || \
      awk -v b="${site_base}" '/base:/ { sub(/base:.*/, "base: \047" b "\047,") } { print }' "$cfg" > "${cfg}.tmp" && mv "${cfg}.tmp" "$cfg"
  else
    awk -v b="${site_base}" '/defineConfig\(\{/ { print; print "\tbase: \047" b "\047,"; next } { print }' \
      "$cfg" > "${cfg}.tmp" && mv "${cfg}.tmp" "$cfg"
  fi
}

trigger_redeploy() {
  local target_sha="${TARGET_SHA:-}"

  # Checkout work tree из bare-репо
  mkdir -p "$WORK_TREE"
  GIT_DIR="$REPO_ROOT" GIT_WORK_TREE="$WORK_TREE" git checkout -f main 2>/dev/null
  chown -R git:git "$WORK_TREE" 2>/dev/null || true

  # Inject base path into astro config (same as post-receive hook does)
  # Required when building a new image — cache hits skip build so this is harmless
  inject_base_path "$WORK_TREE" "$SITE_PATH"

  local DEPLOY_ID
  DEPLOY_ID="rollback-$(date +%s)-$$"
  local REDIS_RESULT_KEY="deploy:done:${SITE_PATH}:${DEPLOY_ID}"
  # "hash" — поле которое читает deploy_worker.sh; target_sha передаётся для Docker-кэша
  local DEPLOY_META="{\"hash\":\"${SITE_PATH}\",\"deploy_id\":\"${DEPLOY_ID}\",\"target_sha\":\"${target_sha}\"}"

  if redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" RPUSH deploy_queue "$DEPLOY_META" >/dev/null 2>&1; then
    local RESULT
    RESULT=$(timeout "$DEPLOY_TIMEOUT" \
      redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" --raw \
      BLPOP "${REDIS_RESULT_KEY}" "$DEPLOY_TIMEOUT" 2>/dev/null | tail -n +2 || echo "timeout")

    if [[ "$RESULT" == "ok" ]]; then
      return 0
    elif [[ "$RESULT" == "failed"* ]]; then
      json_error "DEPLOY_FAILED" "Deploy failed after rollback"
      exit 10
    else
      json_error "DEPLOY_TIMEOUT" "Deploy timed out — site may not have updated"
      exit 11
    fi
  else
    # Redis недоступен — деплой напрямую
    if ! TARGET_SHA="$target_sha" "${SCRIPTS_DIR}/deploy_single.sh" "$SITE_PATH" "$DEPLOY_ID"; then
      json_error "DEPLOY_FAILED" "Direct deploy failed after rollback"
      exit 10
    fi
  fi
}
