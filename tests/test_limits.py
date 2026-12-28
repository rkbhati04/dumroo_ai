import asyncio
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import gateway as model_gateway, limits
from backend.api import build
from backend.runtime import Decisions


@pytest.fixture
def clock(monkeypatch):
    now = SimpleNamespace(seconds=1000)
    fake = SimpleNamespace(monotonic=lambda: now.seconds)
    monkeypatch.setattr(limits, 'time', fake)
    monkeypatch.setattr(model_gateway, 'time', fake)
    monkeypatch.setenv('GEMINI_API_KEY', 'fixture-only')
    monkeypatch.setenv('DUMROO_GEMINI_MODEL', 'gemini-fixture')
    return now


def test_rate_windows_and_atomicity(clock):
    budget = limits.RequestBudgets()
    for i in range(12):
        assert budget.admit(str(i // 5), 'run', 'gemini') == 0
    assert budget.admit('new', 'run', 'gemini') == 60
    assert len(budget.history['run']) == 12
    clock.seconds += 59.4
    assert budget.admit('0', 'gemini') == 1
    clock.seconds += 1
    assert budget.admit('0', 'gemini') == 0


def test_api_size_and_safe_auth_errors(clock):
    with TestClient(build(), headers={'x-mesh': '1'}) as client:
        too_big = b'x' * (limits.MAX_BODY + 1)
        for payload in [too_big, iter([too_big[:-1], b'x'])]:
            assert client.post('/api/login', content=payload).status_code == 413
        invalid = client.post('/api/login', json={'password': 'private-input'})
        assert invalid.status_code == 422 and 'private-input' not in invalid.text
        data = {'name': 'unknown', 'password': 'private-input'}
        for _ in range(15):
            result = client.post('/api/login', json=data)
            assert result.status_code == 400 and 'private-input' not in result.text
        blocked = client.post('/api/login', json=data)
        assert blocked.status_code == 429 and blocked.headers['retry-after'] == '60'
        clock.seconds += 60
        assert client.post('/api/login', json=data).status_code == 400


def mock_gateway(handler):
    gateway = model_gateway.Gateway()
    gateway._client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        event_hooks={'response': [model_gateway.bound_response]})
    return gateway


def success():
    return httpx.Response(200, json={'candidates': [
        {'finishReason': 'STOP', 'content': {'parts': [{'text': 'audit'}]}}]})


@pytest.mark.parametrize('status,attempts,pause', [(429, 1, 180), (403, 1, 300), (503, 3, 60)])
def test_gemini_cooldown_and_single_probe(clock, status, attempts, pause):
    async def exercise():
        calls = []
        entered, resume = asyncio.Event(), asyncio.Event()

        async def provider(request):
            calls.append(request.url.host)
            if len(calls) <= attempts:
                return httpx.Response(status, headers={'retry-after': '180'})
            entered.set()
            await resume.wait()
            return success()

        gateway = mock_gateway(provider)
        decisions = Decisions(gateway, True)
        for _ in range(attempts):
            assert await decisions.choose('reconcile daily sales') == 'reconcile'
        assert all('fallback' in mode for mode in decisions.modes)
        clock.seconds += pause - 1
        with pytest.raises(ValueError, match='cooling'):
            await gateway.gemini('audit')
        assert len(calls) == attempts
        clock.seconds += 1
        probe = asyncio.create_task(gateway.gemini('audit'))
        await asyncio.wait_for(entered.wait(), 2)
        with pytest.raises(ValueError, match='cooling'):
            await gateway.gemini('audit')
        resume.set()
        assert await probe == 'audit'
        assert await gateway.gemini('audit') == 'audit'
        assert len(calls) == attempts + 2
        await gateway.close()
    asyncio.run(exercise())


def test_gemini_rolling_caps(clock):
    async def exercise():
        calls = []

        def provider(request):
            calls.append(1)
            return success()

        gateway = mock_gateway(provider)
        with pytest.raises(ValueError):
            await gateway.gemini('x' * 1025)
        for _ in range(5):
            for _ in range(24):
                assert await gateway.gemini('audit') == 'audit'
            with pytest.raises(ValueError, match='cooling'):
                await gateway.gemini('audit')
            clock.seconds += 60
        with pytest.raises(ValueError, match='cooling'):
            await gateway.gemini('audit')
        assert len(calls) == 120
        clock.seconds += 3300
        assert await gateway.gemini('audit') == 'audit'
        await gateway.close()
    asyncio.run(exercise())


def test_stream_limit_stops_buffering(clock):
    class Oversize(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'x' * model_gateway.MAX_RESPONSE
            yield b'x'
            pytest.fail('Read beyond byte budget')

    async def exercise():
        gateway = mock_gateway(lambda request: httpx.Response(200, stream=Oversize()))
        decisions = Decisions(gateway, True)
        assert await decisions.choose('reconcile sales') == 'reconcile'
        assert 'fallback' in decisions.modes[0]
        await gateway.close()
    asyncio.run(exercise())
