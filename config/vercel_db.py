"""Ensure writable SQLite schema tables exist on Vercel serverless cold starts."""
import os
import threading
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import connection

_lock = threading.Lock()
_schema_ready = False

REQUIRED_TABLES = ('django_session', 'auth_user', 'accounts_department', 'accounts_studentprofile')


def ensure_vercel_schema():
    global _schema_ready
    if _schema_ready or not (os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV')):
        return
    with _lock:
        if _schema_ready:
            return
        Path(settings.MEDIA_ROOT).mkdir(parents=True, exist_ok=True)
        try:
            existing_tables = set(connection.introspection.table_names())
        except Exception:
            existing_tables = set()
        if not all(tbl in existing_tables for tbl in REQUIRED_TABLES):
            call_command('migrate', interactive=False, verbosity=0)
        _schema_ready = True


class EnsureVercelMigrationsMiddleware:
    """Runs once per warm Vercel worker before session/auth/view queries."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ensure_vercel_schema()
        return self.get_response(request)
