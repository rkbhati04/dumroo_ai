"""Single-process entry point for a persistent host behind HTTPS."""
import os
import re
from pathlib import Path

from .api import build


def create_app():
    host = os.environ['RELAY_HOST'].lower().strip()
    if not re.fullmatch(r'[a-z0-9-]+(?:[.][a-z0-9-]+)+', host):
        raise ValueError('Set RELAY_HOST to a DNS hostname without protocol or path')
    volume = Path(os.environ['RELAY_DATA_DIR'])
    if not volume.is_absolute() or not volume.is_dir():
        raise ValueError('Mount a persistent directory at RELAY_DATA_DIR')
    return build(volume / 'mesh.db', public_host=host)
