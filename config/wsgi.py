import os
from pathlib import Path
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()

# On Vercel serverless runtime, /var/task is read-only so SQLite runs in
# /tmp/db.sqlite3. Ensure migrations run on cold start so tables exist.
if os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV'):
    tmp_db = Path('/tmp/db.sqlite3')
    Path('/tmp/media').mkdir(parents=True, exist_ok=True)
    if not tmp_db.exists() or tmp_db.stat().st_size == 0:
        from django.core.management import call_command
        call_command('migrate', interactive=False, verbosity=0)
