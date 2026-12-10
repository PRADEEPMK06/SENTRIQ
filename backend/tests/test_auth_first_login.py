import pytest

from app.core.security import hash_password
from app.models.tables import User


@pytest.mark.asyncio
async def test_admin_must_change_initial_password_before_using_api(client, test_db):
    async with test_db() as db:
        db.add(
            User(
                username="admin",
                password_hash=hash_password("initial-password"),
                role="admin",
                must_change_password=True,
            )
        )
        await db.commit()

    login = await client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "initial-password"},
    )
    assert login.status_code == 200
    assert login.json()["must_change_password"] is True
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    blocked = await client.get("/api/v1/incidents", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "Password change required"

    changed = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "initial-password", "new_password": "a-new-password-123"},
    )
    assert changed.status_code == 200
    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.json()["must_change_password"] is False
