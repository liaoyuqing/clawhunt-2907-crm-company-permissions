"""Behavioural checks around the matrix: health-score, delete/restore, merge,
create defaults and lifecycle, all observed through HTTP with real assertions."""

from __future__ import annotations

from tests.support import auth, company_ids

IDS = company_ids()


def _get(client, actor_id: str, company_key: str):
    return client.get(f"/api/crm/companies/{IDS[company_key]}", headers=auth(actor_id))


def test_service_writes_health_score(client):
    response = client.post(
        f"/api/crm/companies/{IDS['A1']}/health-score",
        json={"score": 91},
        headers=auth("u-svc"),
    )
    assert response.status_code == 200, response.text
    assert response.json()["health_score"] == 91
    assert _get(client, "u-view", "A1").json()["health_score"] == 91

    history = client.get(f"/api/crm/companies/{IDS['A1']}/history", headers=auth("u-view"))
    actions = [row["action"] for row in history.json()]
    assert "health_score" in actions


def test_health_score_rejects_out_of_range_value(client):
    response = client.post(
        f"/api/crm/companies/{IDS['A1']}/health-score",
        json={"score": 101},
        headers=auth("u-svc"),
    )
    assert response.status_code == 422


def test_service_cannot_write_companies(client):
    created = client.post(
        "/api/crm/companies",
        json={"name": "示例企业-服务写入（虚构）", "owner_user_id": "u-svc", "site_id": "site-north"},
        headers=auth("u-svc"),
    )
    assert created.status_code == 403
    deleted = client.delete(f"/api/crm/companies/{IDS['A1']}", headers=auth("u-svc"))
    assert deleted.status_code == 403


def test_health_score_denied_for_human_roles(client):
    for actor_id in ("u-admin", "u-ops", "u-am1", "u-view"):
        response = client.post(
            f"/api/crm/companies/{IDS['A1']}/health-score",
            json={"score": 99},
            headers=auth(actor_id),
        )
        assert response.status_code == 403, actor_id
    assert _get(client, "u-view", "A1").json()["health_score"] == 82


def test_delete_then_restore_roundtrip(client):
    deleted = client.delete(f"/api/crm/companies/{IDS['A1']}", headers=auth("u-admin"))
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert _get(client, "u-admin", "A1").status_code == 404

    listing = client.get("/api/crm/companies", headers=auth("u-admin"))
    assert IDS["A1"] not in {item["id"] for item in listing.json()}

    dedup = client.get(
        "/api/crm/companies/dedup-candidates",
        params={"name": "示例企业"},
        headers=auth("u-admin"),
    )
    assert IDS["A1"] not in {item["id"] for item in dedup.json()}

    restored = client.post(f"/api/crm/companies/{IDS['A1']}/restore", headers=auth("u-ops"))
    assert restored.status_code == 200, restored.text
    assert restored.json()["deleted_at"] is None
    assert _get(client, "u-view", "A1").status_code == 200

    history = client.get(f"/api/crm/companies/{IDS['A1']}/history", headers=auth("u-view"))
    actions = [row["action"] for row in history.json()]
    assert actions.count("delete") == 1
    assert actions.count("restore") == 1


def test_restore_of_live_company_is_404(client):
    response = client.post(f"/api/crm/companies/{IDS['A1']}/restore", headers=auth("u-admin"))
    assert response.status_code == 404


def test_merge_soft_deletes_source_and_keeps_target(client):
    response = client.post(
        "/api/crm/companies/merge",
        json={"source_company_id": IDS["A2"], "target_company_id": IDS["A1"]},
        headers=auth("u-admin"),
    )
    assert response.status_code == 200, response.text
    assert response.json()["id"] == IDS["A1"]
    assert _get(client, "u-admin", "A2").status_code == 404
    assert _get(client, "u-admin", "A1").status_code == 200

    history = client.get(f"/api/crm/companies/{IDS['A1']}/history", headers=auth("u-view"))
    assert "merge_in" in [row["action"] for row in history.json()]


def test_merge_rejects_same_company_twice(client):
    response = client.post(
        "/api/crm/companies/merge",
        json={"source_company_id": IDS["A1"], "target_company_id": IDS["A1"]},
        headers=auth("u-admin"),
    )
    assert response.status_code == 422


def test_create_defaults_site_to_actor_scope(client):
    response = client.post(
        "/api/crm/companies",
        json={"name": "示例企业-默认场地（虚构）", "owner_user_id": "u-am1"},
        headers=auth("u-am1"),
    )
    assert response.status_code == 201, response.text
    assert response.json()["site_id"] == "site-north"
    assert response.json()["org_id"] == "org-alpha"


def test_create_requires_site_for_site_less_admin(client):
    response = client.post(
        "/api/crm/companies",
        json={"name": "示例企业-无场地（虚构）", "owner_user_id": "u-admin"},
        headers=auth("u-admin"),
    )
    assert response.status_code == 422


def test_create_rejects_site_outside_scope(client):
    response = client.post(
        "/api/crm/companies",
        json={"name": "示例企业-越场地（虚构）", "owner_user_id": "u-am1", "site_id": "site-south"},
        headers=auth("u-am1"),
    )
    assert response.status_code == 403


def test_create_writes_history_row(client):
    created = client.post(
        "/api/crm/companies",
        json={"name": "示例企业-历史（虚构）", "owner_user_id": "u-am1"},
        headers=auth("u-am1"),
    )
    assert created.status_code == 201
    company_id = created.json()["id"]
    history = client.get(f"/api/crm/companies/{company_id}/history", headers=auth("u-view"))
    assert history.status_code == 200
    assert [row["action"] for row in history.json()] == ["create"]


def test_lifecycle_rejects_unknown_stage(client):
    response = client.post(
        f"/api/crm/companies/{IDS['A1']}/lifecycle",
        json={"stage": "archived"},
        headers=auth("u-admin"),
    )
    assert response.status_code == 422


def test_lifecycle_change_is_recorded(client):
    response = client.post(
        f"/api/crm/companies/{IDS['A1']}/lifecycle",
        json={"stage": "dormant"},
        headers=auth("u-ops"),
    )
    assert response.status_code == 200
    assert response.json()["lifecycle_stage"] == "dormant"
    history = client.get(f"/api/crm/companies/{IDS['A1']}/history", headers=auth("u-view"))
    notes = [row["note"] for row in history.json() if row["action"] == "lifecycle"]
    assert "active -> dormant" in notes
