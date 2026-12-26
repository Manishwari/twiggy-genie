def test_cart_budget_isolation_and_edits(client,bearer):
    h=bearer()
    other=bearer()
    assert client.get("/api/cart",headers=h).json()["items"]==[]
    add=client.post("/api/cart/add",headers=h,json={"dish_id":"D0001","quantity":1})
    assert add.status_code==200,add.text
    assert float(add.json()["total_amount"])==343
    assert client.get("/api/cart",headers=other).json()["items"]==[]
    assert client.patch("/api/cart/items/D0001",headers=h,json={"quantity":2}).status_code==200
    assert client.patch("/api/cart/items/D0001",headers=h,json={"quantity":3}).status_code==400
    assert client.get("/api/cart",headers=h).json()["total_items"]==2
    assert client.delete("/api/cart/items/D0001",headers=h).json()["total_items"]==0

def test_request_specific_budget(client,bearer):
    h=bearer()
    assert client.post("/api/cart/add",headers=h,json={"dish_id":"D0001","quantity":1,"max_total":300}).status_code==400
    assert client.get("/api/cart",headers=h).json()["total_items"]==0
    assert client.post("/api/cart/add",headers=h,json={"dish_id":"D0001","quantity":1,"max_total":500}).status_code==200
    assert client.post("/api/cart/add",headers=h,json={"dish_id":"D0001","quantity":1}).status_code==400
