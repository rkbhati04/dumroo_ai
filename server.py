import argparse
from getpass import getpass
import os
import socket
import sys

import uvicorn

from backend.api import build
from backend.config import RUNTIME, load_settings


def main():
    parser = argparse.ArgumentParser(description='Start the local Relay workspace')
    parser.add_argument('--gemini', action='store_true', help='Prompt privately for a session-only Gemini key')
    args = parser.parse_args()
    load_settings()
    if args.gemini:
        if not sys.stdin.isatty():
            parser.error('Use an interactive terminal for the private key prompt')
        key = getpass('Gemini API key (hidden, this session only): ').strip()
        if not key or not key.isascii() or not key.isprintable():
            parser.error('Provide a valid key')
        os.environ['GEMINI_API_KEY'] = key

    # Claim the port before opening SQLite so a second launch cannot interrupt live jobs.
    with socket.socket() as listener:
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            listener.bind(('127.0.0.1', 8765))
        except OSError:
            parser.error('Port 8765 is unavailable. Stop the existing server before restarting Relay.')
        folder = RUNTIME
        folder.mkdir(exist_ok=True)
        config = uvicorn.Config(build(folder / 'mesh.db'), host='127.0.0.1', port=8765)
        uvicorn.Server(config).run(sockets=[listener])


if __name__ == '__main__':
    main()
