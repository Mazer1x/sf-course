"""
Deploy API — управление версиями задеплоенных сайтов.
Порт 5061.

Эндпоинты:
  POST /api/deploy/rollback   — откат на шаг назад
  POST /api/deploy/forward    — шаг вперёд (отмена rollback)
  POST /api/deploy/status     — текущее состояние (locked, can_back, can_forward)
  GET  /health                — healthcheck

Все эндпоинты принимают {"site_path": "<slug>"} в теле запроса.
site_path — плоский slug сайта, напр. "barbershop-lysinka-29a7160d".
"""
import hmac
import json
import logging
import os
import re
import subprocess
from functools import wraps

from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from config import (
    API_KEY,
    DOMAIN,
    GIT_BASE,
    HOST,
    PORT,
    ROLLBACK_TIMEOUT,
    SCRIPTS_DIR,
)

if not API_KEY:
    raise RuntimeError("DEPLOY_API_KEY is not set — refusing to start without authentication")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

app = Flask(__name__)

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per hour"],
)

# Плоский slug: только буквы, цифры, дефис, подчёркивание.
# Примеры: barbershop-lysinka-29a7160d, my_site-abc123
SITE_PATH_RE = re.compile(r"^[a-zA-Z0-9_-]+$")


# ── Auth ──────────────────────────────────────────────────────────────────────

def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        provided = (request.headers.get("X-API-Key") or "").strip()
        if not provided or not hmac.compare_digest(provided, API_KEY):
            return jsonify({
                "success": False,
                "error": {"code": "UNAUTHORIZED", "message": "Invalid API key"},
            }), 401
        return f(*args, **kwargs)
    return decorated


# ── Helpers ───────────────────────────────────────────────────────────────────

def _err(code, message, status):
    return jsonify({"success": False, "error": {"code": code, "message": message}}), status


def _validate_site_path(site_path):
    """Проверяет формат slug. Возвращает slug или None если невалидный."""
    if not site_path or not SITE_PATH_RE.match(site_path):
        return None
    return site_path


def _repo_root(site_path):
    return os.path.join(GIT_BASE, site_path + ".git")


def _run_script(script_name, site_path):
    """Запускает rollback.sh или forward.sh, возвращает (http_status, json_body)."""
    script = os.path.join(SCRIPTS_DIR, script_name)
    env = os.environ.copy()
    env["GIT_BASE"] = GIT_BASE
    env["SCRIPTS_DIR"] = SCRIPTS_DIR
    env["DOMAIN"] = DOMAIN

    try:
        result = subprocess.run(
            [script, site_path],
            capture_output=True,
            text=True,
            timeout=ROLLBACK_TIMEOUT + 5,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return 504, {"success": False, "error": {"code": "TIMEOUT", "message": "Script timed out"}}
    except Exception:
        log.exception("Failed to run script %s for %s", script_name, site_path)
        return 500, {"success": False, "error": {"code": "INTERNAL", "message": "Internal server error"}}

    try:
        body = json.loads(result.stdout.strip())
    except Exception:
        body = {
            "success": False,
            "error": {
                "code": "SCRIPT_ERROR",
                "message": result.stderr.strip() or result.stdout.strip() or f"exit code {result.returncode}",
            },
        }

    exit_to_http = {
        0: 200,
        2: 409,   # locked (generation in progress or mutex)
        3: 400,   # first commit
        4: 400,   # stack empty
        5: 400,   # not rollback commit
        10: 502,  # deploy failed
        11: 504,  # deploy timeout
    }
    http_status = exit_to_http.get(result.returncode, 500)
    return http_status, body


def _git(repo_root, *args):
    """Выполняет git-команду в bare-репо, возвращает stdout или None."""
    try:
        r = subprocess.run(
            ["git", "-C", repo_root, *args],
            capture_output=True, text=True, timeout=10,
        )
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.route("/api/deploy/rollback", methods=["POST"])
@limiter.limit("10 per minute")
@require_api_key
def rollback():
    """POST {"site_path": "barbershop-lysinka-29a7160d"} → откат на шаг назад."""
    data = request.get_json(silent=True) or {}
    site_path = (data.get("site_path") or "").strip()

    if not _validate_site_path(site_path):
        return _err("INVALID_SITE_PATH", "site_path must be a non-empty alphanumeric slug", 400)

    if not os.path.isdir(_repo_root(site_path)):
        return _err("NOT_FOUND", f"Site not found: {site_path}", 404)

    http_status, body = _run_script("rollback.sh", site_path)
    return jsonify(body), http_status


@app.route("/api/deploy/forward", methods=["POST"])
@limiter.limit("10 per minute")
@require_api_key
def forward():
    """POST {"site_path": "barbershop-lysinka-29a7160d"} → шаг вперёд."""
    data = request.get_json(silent=True) or {}
    site_path = (data.get("site_path") or "").strip()

    if not _validate_site_path(site_path):
        return _err("INVALID_SITE_PATH", "site_path must be a non-empty alphanumeric slug", 400)

    if not os.path.isdir(_repo_root(site_path)):
        return _err("NOT_FOUND", f"Site not found: {site_path}", 404)

    http_status, body = _run_script("forward.sh", site_path)
    return jsonify(body), http_status


@app.route("/api/deploy/status", methods=["POST"])
@limiter.limit("60 per minute")
@require_api_key
def status():
    """POST {"site_path": "..."} → is_generation_locked, can_go_back, can_go_forward."""
    data = request.get_json(silent=True) or {}
    site_path = (data.get("site_path") or "").strip()

    if not _validate_site_path(site_path):
        return _err("INVALID_SITE_PATH", "site_path must be a non-empty alphanumeric slug", 400)

    repo = _repo_root(site_path)

    if not os.path.isdir(repo):
        return _err("NOT_FOUND", f"Site not found: {site_path}", 404)

    # Generation lock
    is_generation_locked = _git(repo, "rev-parse", f"generate-lock/{site_path}") is not None

    # Pointer
    pointer_sha = (
        _git(repo, "rev-parse", f"rollback-pointer/{site_path}")
        or _git(repo, "rev-parse", "refs/heads/main")
        or ""
    )

    # can_go_back: у pointer есть parent?
    can_go_back = bool(pointer_sha and _git(repo, "rev-parse", f"{pointer_sha}^"))

    # can_go_forward: стек не пустой?
    stack_file = os.path.join(repo, "rollback-forward-stack")
    stack_size = 0
    if os.path.isfile(stack_file):
        with open(stack_file) as f:
            lines = [ln.strip() for ln in f if ln.strip()]
            stack_size = len(lines)
    can_go_forward = stack_size > 0

    return jsonify({
        "success": True,
        "data": {
            "is_generation_locked": is_generation_locked,
            "can_go_back": can_go_back,
            "can_go_forward": can_go_forward,
            "pointer": pointer_sha,
            "stack_size": stack_size,
            "url": f"https://{DOMAIN}/{site_path}/",
        },
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "deploy_api"})


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=False)
