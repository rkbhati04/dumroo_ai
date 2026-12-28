"""Single-worker request budgets. No persistent identifiers or request bodies."""
import asyncio
from collections import deque
from math import ceil
import time

from starlette.datastructures import Headers
from starlette.responses import JSONResponse


MAX_BODY = 64 * 1024  # More than 250 maximum-length ledger entries.
WINDOW = 60
# Per client address (before login) or authenticated owner, then whole process.
BUDGETS = {
    'login': (15, 60),
    'signup': (5, 20),
    'demo': (8, 30),
    'create': (15, 90),
    'permissions': (30, 180),
    'ping': (30, 240),
    'run': (20, 100),
    'gemini': (5, 12),
}


class RequestBudgets:
    """One bounded queue per operation. Never key counters on user-provided IDs."""

    def __init__(self):
        self.history = {key: deque() for key in BUDGETS}

    def admit(self, actor, *operations):
        """Reserve every applicable budget together or return seconds until retry."""
        now = time.monotonic()
        retry = 0
        for key in operations:
            individual, total = BUDGETS[key]
            queue = self.history[key]
            while queue and queue[0][0] <= now - WINDOW:
                queue.popleft()
            if len(queue) >= total:
                retry = max(retry, ceil(queue[0][0] + WINDOW - now))
            own = [at for at, who in queue if who == actor]
            if len(own) >= individual:
                retry = max(retry, ceil(own[0] + WINDOW - now))
        if not retry:
            for key in operations:
                self.history[key].append((now, actor))
        return retry


class BodyLimit:
    """Bound streamed and fixed-length POSTs before FastAPI parses the JSON."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] != 'POST':
            return await self.app(scope, receive, send)

        async def reject(status, detail):
            await JSONResponse({'detail': detail}, status_code=status)(scope, receive, send)

        headers = Headers(scope=scope)
        lengths = headers.getlist('content-length')
        if lengths:
            size = lengths[0]
            if len(lengths) > 1 or len(size) > 20 or not size.isascii() or not size.isdigit():
                return await reject(400, 'Invalid request length')
            if int(size) > MAX_BODY:
                return await reject(413, 'Request exceeds 64 KiB')
        body = bytearray()
        try:
            async with asyncio.timeout(10):
                while True:
                    event = await receive()
                    if event['type'] == 'http.disconnect':
                        return
                    chunk = event.get('body', b'')
                    if len(body) + len(chunk) > MAX_BODY:
                        return await reject(413, 'Request exceeds 64 KiB')
                    body.extend(chunk)
                    if not event.get('more_body', False):
                        break
        except TimeoutError:
            return await reject(408, 'Request body timed out')

        if lengths and int(lengths[0]) != len(body):
            return await reject(400, 'Request length mismatch')
        delivered = False

        async def replay():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {'type': 'http.request', 'body': bytes(body), 'more_body': False}

        await self.app(scope, replay, send)
