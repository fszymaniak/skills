from stockroom.jobs import rebuild_totals


def test_needs_token(client):
    assert client.get("/parts", headers={"X-Token": "nope"}).status_code == 401


def test_list_and_sort(client):
    assert [p["name"] for p in client.get("/parts?sort=price_cents&dir=desc").json] == ["Motor", "Bolt"]


def test_search(client):
    assert [p["sku"] for p in client.get("/parts?q=olt").json] == ["B-1"]


def test_import(client):
    r = client.post("/parts/import", data="sku,name,category,price_cents\nN-1,Nut,fixings,20\n")
    assert r.status_code == 201
    assert len(client.get("/parts").json) == 3


def test_staff_directory(client):
    assert [s["name"] for s in client.get("/staff?team=ops").json] == ["Ada", "Bo"]


def test_totals(client, db_path):
    sid = client.post("/suppliers", json={"name": "Acme", "city": "Oslo"}).json["id"]
    client.post(f"/suppliers/{sid}/deliveries", json={"sku": "B-1", "qty": 5})
    rebuild_totals(db_path)
    assert client.get("/suppliers/totals").json == [{"supplier": "Acme", "total": 5}]
