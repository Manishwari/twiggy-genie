import uuid
def prepare(client,h,quantity=1):
    r=client.post("/api/cart/add",headers=h,json={"dish_id":"D0001","quantity":quantity})
    assert r.status_code==200,r.text
    p=client.post("/api/orders/preview",headers=h)
    assert p.status_code==200,p.text
    return p.json()

def test_confirmation_and_isolation(client,bearer):
    h=bearer()
    other=bearer()
    p=prepare(client,h)
    cid=p["confirmation_id"]
    assert client.post("/api/orders/place",headers=h,json={"confirmation_id":str(uuid.uuid4())}).status_code==404
    assert client.post("/api/orders/place",headers=other,json={"confirmation_id":cid}).status_code==404
    assert client.post("/api/orders/place",headers=h,json={"confirmation_id":cid,"confirmed":False}).status_code==400
    assert client.patch("/api/cart/items/D0001",headers=h,json={"quantity":2}).status_code==200
    assert client.post("/api/orders/place",headers=h,json={"confirmation_id":cid}).status_code==400
    cid=client.post("/api/orders/preview",headers=h).json()["confirmation_id"]
    placed=client.post("/api/orders/place",headers=h,json={"confirmation_id":cid})
    assert placed.status_code==201,placed.text
    oid=placed.json()["id"]
    assert client.post("/api/orders/place",headers=h,json={"confirmation_id":cid}).status_code==400
    assert client.get(f"/api/orders/{oid}",headers=other).status_code==404
    assert client.get("/api/cart",headers=h).json()["items"]==[]
    assert client.post(f"/api/orders/{oid}/cancel",headers=h).json()["status"]=="CANCELLED"

def test_two_separate_confirmations(client,bearer):
    h=bearer(budget=5000)
    p=prepare(client,h,7)
    assert p["requires_extra_confirmation"]
    cid=p["confirmation_id"]
    assert client.post("/api/orders/place",headers=h,json={"confirmation_id":cid,"extra_confirmed":True}).status_code==400
    first=client.post("/api/orders/place",headers=h,json={"confirmation_id":cid})
    assert first.json()["status"]=="AWAITING_EXTRA_CONFIRMATION"
    assert client.get("/api/orders",headers=h).json()==[]
    second=client.post("/api/orders/place",headers=h,json={"confirmation_id":cid,"extra_confirmed":True})
    assert second.json()["status"]=="PLACED",second.text

def test_profile_change_invalidates_preview(client,bearer):
    h=bearer()
    p=prepare(client,h)
    profile=client.get("/api/profile/me",headers=h).json()
    assert client.put("/api/profile/me",headers=h,json={**profile,"address":"New delivery address"}).status_code==200
    assert client.post("/api/orders/place",headers=h,json={"confirmation_id":p["confirmation_id"]}).status_code==400
