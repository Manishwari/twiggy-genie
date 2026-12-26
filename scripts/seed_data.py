import asyncio,json
from pathlib import Path
from sqlalchemy import select,func
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.database import AsyncSessionLocal,engine
from app.models.restaurant import Restaurant
from app.models.dish import Dish

def read_data(name):
    files=list(Path(__file__).resolve().parents[1].joinpath("data/raw").rglob(name))
    if len(files)!=1: raise RuntimeError(f"Expected exactly one {name}, found {len(files)}")
    return json.loads(files[0].read_text(encoding="utf-8-sig"))

async def seed_data():
    restaurants,dishes=read_data("restaurants.json"),read_data("dishes.json")
    if len(restaurants)!=120 or len(dishes)!=3000:
        raise ValueError("Expected 120 restaurants and 3000 dishes")
    assert len({r["id"] for r in restaurants})==120 and len({d["id"] for d in dishes})==3000
    insert=pg_insert if engine.dialect.name=="postgresql" else sqlite_insert
    async with AsyncSessionLocal() as db:
        async with db.begin():
            for model,records in ((Restaurant,restaurants),(Dish,dishes)):
                for start in range(0,len(records),100):
                    stmt=insert(model).values(records[start:start+100])
                    await db.execute(stmt.on_conflict_do_nothing(index_elements=["id"]))
        counts=[await db.scalar(select(func.count()).select_from(m)) for m in (Restaurant,Dish)]
        if counts!=[120,3000]: raise RuntimeError(f"Unexpected database counts {counts}")
        print(f"Seeded/verified: {counts[0]} restaurants, {counts[1]} dishes")
async def main():
    try: await seed_data()
    finally: await engine.dispose()

if __name__=="__main__": asyncio.run(main())
