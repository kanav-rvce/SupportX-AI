import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('STORAGE_PATH', '/tmp/sessions')  # serverless filesystem is read-only except /tmp
from app_simple import app  # noqa: E402,F401
