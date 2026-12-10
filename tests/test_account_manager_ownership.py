"""AC4: account_manager edits only companies it owns.

Same org, same site, different owner -> 403 (not 404, the record is visible).
Own company -> 200 and the change is persisted.
"""

from __future__ import annotations

from tests.support import auth, company_ids

IDS = company_ids()


def _get(client, actor_id: str, company_key: str) -> dict:
    response = client.get(f"/api/crm/companies/{IDS[company_key]}", headers=auth(actor_id))
    assert response.status_code == 200, response.text
    return response.json()


def test_account_manager_updates_own_company(client):
    response = client.patch(
        f"/api/crm/companies/{IDS['A1']}",
        json={"name": "示例企业甲（虚构，客户经理改写）"},
        headers=auth("u-am1"),
    )
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "示例企业甲（虚构，客户经理改写）"
    assert _get(client, "u-am1", "A1")["name"] == "示例企业甲（虚构，客户经理改写）"


def test_account_manager_cannot_update_another_managers_company(client):
    before = _get(client, "u-view", "A2")["name"]
    response = client.patch(
        f"/api/crm/companies/{IDS['A2']}",
        json={"name": "不应写入的名称"},
        headers=auth("u-am1"),
    )
    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "account_manager may only modify companies it owns"
    assert _get(client, "u-view", "A2")["name"] == before


def test_other_account_manager_cannot_update_my_company(client):
    response = client.patch(
        f"/api/crm/companies/{IDS['A1']}",
        json={"name": "不应写入的名称"},
        headers=auth("u-am2"),
    )
    assert response.status_code == 403


def test_403_is_not_used_for_out_of_site_records(client):
    """An out-of-site company stays 404 for an account_manager, not 403."""
    response = client.patch(
        f"/api/crm/companies/{IDS['A3']}",
        json={"name": "不应写入的名称"},
        headers=auth("u-am1"),
    )
    assert response.status_code == 404


def test_ops_manager_can_update_another_managers_company(client):
    response = client.patch(
        f"/api/crm/companies/{IDS['A2']}",
        json={"name": "示例企业乙（虚构，运营经理改写）"},
        headers=auth("u-ops"),
    )
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "示例企业乙（虚构，运营经理改写）"


def test_reassignment_moves_the_edit_right(client):
    reassigned = client.patch(
        f"/api/crm/companies/{IDS['A1']}",
        json={"owner_user_id": "u-am2"},
        headers=auth("u-admin"),
    )
    assert reassigned.status_code == 200
    assert reassigned.json()["owner_user_id"] == "u-am2"

    old_owner = client.patch(
        f"/api/crm/companies/{IDS['A1']}",
        json={"name": "旧负责人不应写入"},
        headers=auth("u-am1"),
    )
    assert old_owner.status_code == 403

    new_owner = client.patch(
        f"/api/crm/companies/{IDS['A1']}",
        json={"name": "示例企业甲（虚构，新负责人改写）"},
        headers=auth("u-am2"),
    )
    assert new_owner.status_code == 200


def test_account_manager_cannot_delete_even_own_company(client):
    response = client.delete(f"/api/crm/companies/{IDS['A1']}", headers=auth("u-am1"))
    assert response.status_code == 403


def test_account_manager_lifecycle_requires_ownership(client):
    denied = client.post(
        f"/api/crm/companies/{IDS['A2']}/lifecycle",
        json={"stage": "dormant"},
        headers=auth("u-am1"),
    )
    assert denied.status_code == 403
    allowed = client.post(
        f"/api/crm/companies/{IDS['A1']}/lifecycle",
        json={"stage": "dormant"},
        headers=auth("u-am1"),
    )
    assert allowed.status_code == 200
    assert allowed.json()["lifecycle_stage"] == "dormant"


def test_read_only_roles_cannot_update(client):
    for actor_id in ("u-sales", "u-fin", "u-view", "u-svc"):
        response = client.patch(
            f"/api/crm/companies/{IDS['A1']}",
            json={"name": "不应写入的名称"},
            headers=auth(actor_id),
        )
        assert response.status_code == 403, actor_id
