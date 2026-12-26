def test_signup_login_profile(client):
    data={"name":"Test","email":"test-signup@example.com","password":"Strong-test-password","city":"Hyderabad",
          "diet":"jain","allergens":["soy"],"budget":500,"address":"Demo address"}
    r=client.post("/api/auth/register",json=data)
    assert r.status_code==201,r.text
    assert "hashed_password" not in r.json()
    assert client.post("/api/auth/login",json={"email":data["email"],"password":"incorrect"}).status_code==401
    token=client.post("/api/auth/login",json={"email":data["email"],"password":data["password"]}).json()["access_token"]
    h={"Authorization":"Bearer "+token}
    result=client.get("/api/profile/me",headers=h).json()
    assert result["diet"]=="jain"
    assert client.get("/api/profile/me").status_code==401
    assert client.get("/api/profile/me",headers={"Authorization":"Bearer invalid"}).status_code==401
    updated=client.put("/api/profile/me",headers=h,json={**data,"budget":800})
    assert updated.status_code==200 and updated.json()["budget"]==800
