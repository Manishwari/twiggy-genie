def test_authenticated_mcp_discovery(client,bearer):
    payload={"jsonrpc":"2.0","id":1,"method":"tools/list"}
    assert client.post("/mcp",json=payload).status_code==401
    h={**bearer(),"Accept":"application/json, text/event-stream","Host":"localhost"}
    init=client.post("/mcp",headers=h,json={"jsonrpc":"2.0","id":0,"method":"initialize",
        "params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}})
    assert init.status_code==200,init.text
    listed=client.post("/mcp",headers=h,json=payload)
    assert listed.status_code==200,listed.text
    names={t["name"] for t in listed.json()["result"]["tools"]}
    assert {"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order"}<=names
