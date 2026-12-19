from app.db import User
from test_safety import register


def test_private_guest(client):
    start = '/api/v1/driver-session'
    assert client.post(start).json() == {'guest': True, 'admin': False}
    first = client.get('/api/v1/auth/me').json()
    assert client.get('/api/v1/admin/discovery').status_code == 403
    assert client.post('/api/v1/mobility/consent', json={'granted': True}).is_success
    client.post(start)
    assert client.get('/api/v1/auth/me').json()['id'] == first['id']
    with client.factory() as db:
        assert db.query(User).count() == 1
    client.cookies.clear()
    client.post(start)
    assert client.get('/api/v1/auth/me').json()['id'] != first['id']
    assert client.get('/api/v1/mobility/consent').json()['granted'] is False
    assert client.post('/api/v1/auth/login', json={'email':first['email'], 'password':'no-guest-password'}).status_code == 401


def test_keep_operator_session(client):
    register(client, administrator=True)
    assert client.post('/api/v1/driver-session').json() == {'admin': True, 'guest': False}
    assert client.get('/api/v1/admin/discovery').is_success
