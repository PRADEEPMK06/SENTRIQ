import pytest
from sqlalchemy import select

from app.core.audit import write_audit
from app.core.security import hash_password, verify_password
from app.models.tables import AuditLog, User


@pytest.mark.asyncio
async def test_password_hash_round_trip():
    hashed = hash_password("secret")
    assert verify_password("secret", hashed)
    assert not verify_password("wrong", hashed)


@pytest.mark.asyncio
async def test_login_and_audit(test_db):
    async with test_db() as db:
        db.add(User(username="viewer", password_hash=hash_password("pw"), role="viewer"))
        await db.commit()
    async with test_db() as db:
        await write_audit(db, "viewer", "test", None, ["E1"], "ok")
        await db.commit()
        row = (await db.execute(select(AuditLog))).scalar_one()
        assert row.evidence_ids == ["E1"]
