"""Resolve local resources independently of the terminal working directory."""
import os
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / 'frontend'
RUNTIME = ROOT / '.runtime'


def load_settings(path=ROOT / '.env'):
    """Only import Relay settings. Explicit process settings take priority."""
    settings = dotenv_values(path, encoding='utf-8-sig', interpolate=False)
    for name in ('GEMINI_API_KEY', 'DUMROO_GEMINI_MODEL', 'DUMROO_LOCAL_MODEL'):
        value = settings.get(name)
        if value and value.strip():
            os.environ.setdefault(name, value.strip())
