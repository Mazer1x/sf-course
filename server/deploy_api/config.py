"""Конфигурация Deploy API."""
import os
from pathlib import Path

from dotenv import load_dotenv

_DIR = Path(__file__).resolve().parent
load_dotenv(_DIR / ".env")

HOST = os.getenv("DEPLOY_API_HOST", "0.0.0.0")
PORT = int(os.getenv("DEPLOY_API_PORT", "5061"))

API_KEY = (os.getenv("DEPLOY_API_KEY") or "").strip()

GIT_BASE    = os.getenv("DEPLOY_GIT_BASE",    "/var/git/sites")
SITES_BASE  = os.getenv("DEPLOY_SITES_BASE",  "/opt/deploy")
SCRIPTS_DIR = os.getenv("DEPLOY_SCRIPTS_DIR", "/opt/deploy_api/scripts")
DOMAIN      = os.getenv("DEPLOY_DOMAIN",      "automatoria.ru")

ROLLBACK_TIMEOUT = int(os.getenv("DEPLOY_ROLLBACK_TIMEOUT", "300"))
