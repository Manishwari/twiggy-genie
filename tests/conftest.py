import os
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Never touch a developer's existing database.
os.environ["SECRET_KEY"]="pytest-secret-not-for-production-0123456789abcd"
os.environ["DATABASE_URL"]="sqlite+aiosqlite:///"+str(Path(tempfile.mkdtemp())/"test.db")
os.environ["GENIE_MODE"]="rules"
os.environ["GOOGLE_API_KEY"]=""

from app.database import Base,engine
import app.models
from scripts.seed_data import seed_data
from app.main import app

@pytest.fixture(scope="session")
def client():
    import asyncio
    async def setup():
        async with engine.begin() as conn: await conn.run_sync(Base.metadata.create_all)
        await seed_data()
        await engine.dispose()
    asyncio.run(setup())
    with TestClient(app) as c:
        yield c

@pytest.fixture
def bearer(client):
    def make(**overrides):
        data={"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":1000,**overrides}
        r=client.post("/api/eval/token",json=data)
        assert r.status_code==200,r.text
        return {"Authorization":"Bearer "+r.json()["token"]}
    return make
