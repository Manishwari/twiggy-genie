def test_catalogue_filters(client,bearer):
    h=bearer(budget=300)
    r=client.get("/api/restaurants",headers=h,params={"max_price":300,"max_eta":30,"min_spice":3})
    assert r.status_code==200,r.text
    for restaurant in r.json():
        assert restaurant["city"]=="Bengaluru" and restaurant["is_open"]
        assert "description" not in restaurant
        for dish in restaurant["matching_dishes"]:
            assert dish["veg_type"]=="veg" and "peanut" not in dish["allergens"]
            assert float(dish["price"])<=300 and dish["estimated_delivery_minutes"]<=30
            assert dish["spice_level"]>=3
