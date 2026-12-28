from fastapi.testclient import TestClient

from backend.hosted import create_app


def test_hosted_boundary_and_restart(monkeypatch, tmp_path):
    host = 'relay.example.org'
    origin = 'https://' + host
    monkeypatch.setenv('RELAY_HOST', host)
    monkeypatch.setenv('RELAY_DATA_DIR', str(tmp_path))
    with TestClient(create_app(), base_url=origin, headers={'x-mesh': '1'}) as client:
        assert client.get('/healthz').json() == {'status': 'ok'}
        assert client.get('/', headers={'host': 'other.example.org'}).status_code == 400
        assert client.post('/api/demo', headers={'origin': 'https://other.example.org'}).status_code == 403
        response = client.post('/api/demo', headers={'origin': origin})
        assert response.status_code == 200
        assert 'Secure' in response.headers['set-cookie']
        cookies = dict(client.cookies)
        lead = client.get('/api/state').json()['agents'][0]['id']
    with TestClient(create_app(), base_url=origin, cookies=cookies) as client:
        assert client.get('/api/state').json()['agents'][0]['id'] == lead
