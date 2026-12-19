import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from schemas.account_schema import CreateAccountSchema
from schemas.user_schema import CreateUserSchema
from schemas.lead_schema import CreateLeadSchema, LeadConvertRequest
from schemas.deal_schema import CreateDealSchema
from schemas.pipeline_schema import CreatePipelineSchema
from schemas.stage_schema import CreateStageSchema


async def _auth_headers(client, email="owner@test.com", password="secret", role="owner"):
    await client.post("/api/v1/accounts/", json={"name": "Test Account"})
    acc = (await client.get("/api/v1/accounts/", params={"name": "Test Account"})).json()["accounts"][0]
    await client.post("/api/v1/users/", json={
        "name": "Owner", "email": email, "password": password,
        "account_id": acc["id"], "role": role,
    })
    form = {"username": email, "password": password}
    r = await client.post("/api/v1/tokens/", data=form)
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, acc["id"]


@pytest.mark.asyncio
async def test_lead_conversion(client):
    headers, acc_id = await _auth_headers(client)
    # create pipeline + stage
    p = (await client.post("/api/v1/pipelines/", json={"name": "Pipeline", "account_id": acc_id}, headers=headers)).json()
    s = (await client.post("/api/v1/stages/", json={"name": "New", "pipeline_id": p["id"], "order_index": 0}, headers=headers)).json()
    # create lead
    lead = (await client.post("/api/v1/leads/", json={
        "first_name": "Ivan", "last_name": "Petrov", "email": "ivan@test.com",
        "phone": "+79000000000", "company_name": "Acme", "account_id": acc_id,
    }, headers=headers)).json()
    # convert
    r = await client.post(f"/api/v1/leads/{lead['id']}/convert/", json={
        "pipeline_id": p["id"], "stage_id": s["id"],
    }, headers=headers)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["deal_id"] is not None
    assert body["lead_id"] == lead["id"]
    # lead marked converted
    lead2 = (await client.get(f"/api/v1/leads/{lead['id']}/", headers=headers)).json()
    assert lead2["status"] == "converted"
    assert lead2["converted_deal_id"] == body["deal_id"]
    # deal linked to contact/company
    deal = (await client.get(f"/api/v1/deals/{body['deal_id']}/", headers=headers)).json()
    assert deal["contact_id"] is not None
    assert deal["company_id"] is not None
    # cannot convert twice
    r2 = await client.post(f"/api/v1/leads/{lead['id']}/convert/", json={
        "pipeline_id": p["id"], "stage_id": s["id"],
    }, headers=headers)
    assert r2.status_code == 400


@pytest.mark.asyncio
async def test_deal_recalculate(client):
    headers, acc_id = await _auth_headers(client)
    p = (await client.post("/api/v1/pipelines/", json={"name": "Pipeline", "account_id": acc_id}, headers=headers)).json()
    s = (await client.post("/api/v1/stages/", json={"name": "New", "pipeline_id": p["id"], "order_index": 0}, headers=headers)).json()
    # product
    prod = (await client.post("/api/v1/products/", json={
        "sku": "P1", "name": "Product 1", "price": 100, "currency": "RUB", "account_id": acc_id,
    }, headers=headers)).json()
    deal = (await client.post("/api/v1/deals/", json={
        "name": "Deal", "pipeline_id": p["id"], "stage_id": s["id"], "account_id": acc_id,
    }, headers=headers)).json()
    # add product line item
    await client.post(f"/api/v1/deals/{deal['id']}/products/", json={
        "deal_id": deal["id"], "product_id": prod["id"], "quantity": 2, "unit_price": 100, "currency": "RUB",
    }, headers=headers)
    # recalc
    r = await client.post(f"/api/v1/deals/{deal['id']}/recalculate/", headers=headers)
    assert r.status_code == 200, r.text
    deal2 = r.json()
    assert deal2["amount"] == 200.0


@pytest.mark.asyncio
async def test_funnel_stats(client):
    headers, acc_id = await _auth_headers(client)
    p = (await client.post("/api/v1/pipelines/", json={"name": "Pipeline", "account_id": acc_id}, headers=headers)).json()
    swon = (await client.post("/api/v1/stages/", json={"name": "Won", "pipeline_id": p["id"], "order_index": 0, "is_closed_won": True}, headers=headers)).json()
    slost = (await client.post("/api/v1/stages/", json={"name": "Lost", "pipeline_id": p["id"], "order_index": 1, "is_closed_lost": True}, headers=headers)).json()
    import datetime
    base = datetime.datetime(2026, 1, 1)
    await client.post("/api/v1/deals/", json={"name": "D1", "pipeline_id": p["id"], "stage_id": swon["id"], "amount": 100, "account_id": acc_id}, headers=headers)
    await client.post("/api/v1/deals/", json={"name": "D2", "pipeline_id": p["id"], "stage_id": slost["id"], "amount": 50, "account_id": acc_id}, headers=headers)
    r = await client.get("/api/v1/stats/funnel/", params={"start": "2026-01-01", "end": "2026-12-31", "pipeline_id": p["id"]}, headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    stages = {i["stage_name"]: i for i in body["items"]}
    assert stages["Won"]["deals_count"] == 1
    assert stages["Lost"]["deals_count"] == 1
    assert body["items"][0]["win_rate"] == 50.0
