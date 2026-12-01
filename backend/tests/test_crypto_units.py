"""Crypto is counted to 8 decimals (one satoshi is 0.00000001 BTC), so a holding's units take 8 decimals."""

from decimal import Decimal

from .conftest import headers


def test_bitcoin_units_keep_eight_decimals(client, make_user):
    h = headers(make_user("asha"))
    r = client.post("/api/investments", json={"kind": "CRYPTO", "name": "Bitcoin", "units": "0.00012345",
                                              "invested": "1000"}, headers=h)
    assert r.status_code in (200, 201), r.text
    btc = next(x for x in client.get("/api/investments", headers=h).json()["holdings"] if x["name"] == "Bitcoin")
    assert Decimal(str(btc["units"])) == Decimal("0.00012345")

    r = client.put(f"/api/investments/{btc['id']}", json={"kind": "CRYPTO", "name": "Bitcoin", "units": "0.00000001"}, headers=h)
    assert r.status_code == 200, r.text
    btc = next(x for x in client.get("/api/investments", headers=h).json()["holdings"] if x["id"] == btc["id"])
    assert Decimal(str(btc["units"])) == Decimal("0.00000001")

    # Past a satoshi is still refused
    r = client.put(f"/api/investments/{btc['id']}", json={"kind": "CRYPTO", "name": "Bitcoin", "units": "0.000000001"}, headers=h)
    assert r.status_code == 422
