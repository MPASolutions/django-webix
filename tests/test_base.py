import pytest


@pytest.mark.django_db
def test_fake_login_view(client):
    response = client.get("/mylogin")
    assert response.status_code == 200
