import importlib.util
import json
import sqlite3
import sys

from conftest import ROOT, login


def test_customer_cannot_read_another_customer(workspace):
    client = workspace["client"]
    login(client, "customer")

    assert client.get("/api/customers/me").status_code == 200
    response = client.get("/api/customers/user_001")

    assert response.status_code == 403


def test_auditor_sees_request_evidence_without_customer_identity(workspace):
    client = workspace["client"]
    login(client, "admin")
    created = client.post(
        "/api/erasure-requests", json={"customer_id": "user_402"}
    ).get_json()

    client.post("/api/auth/logout")
    login(client, "auditor")

    listed = client.get("/api/erasure-requests").get_json()["items"][0]
    detail = client.get(f"/api/erasure-requests/{created['id']}").get_json()
    overview = client.get("/api/reports/overview")

    assert "customer_id" not in listed
    assert listed["customer_ref"]
    assert "customer_id" not in detail
    assert "customer_id" not in overview.get_json()["recent_requests"][0]
    assert client.get("/api/customers").status_code == 403
    assert client.get("/api/customers/user_402").status_code == 403


def test_required_consent_cannot_be_withdrawn(workspace):
    client = workspace["client"]
    login(client, "customer")

    response = client.patch(
        "/api/consents/user_402:order_processing/withdraw"
    )

    assert response.status_code == 400
    assert workspace["store"].get(
        "consent_records", "user_402:order_processing"
    )["status"] == "active"


def test_withdrawing_marketing_consent_blocks_seed_sms(workspace, monkeypatch):
    client = workspace["client"]
    login(client, "customer")
    monkeypatch.setenv("CONSENTTRACE_STATE_DB", str(workspace["state_db"]))

    module_spec = importlib.util.spec_from_file_location(
        "seed_service_under_test", ROOT / "seed_app" / "app.py"
    )
    seed_service = importlib.util.module_from_spec(module_spec)
    sys.modules[module_spec.name] = seed_service
    module_spec.loader.exec_module(seed_service)
    assert seed_service.promotional_consent_active("user_402")

    response = client.patch(
        "/api/consents/user_402:promotional_messages/withdraw"
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "withdrawn"
    assert not seed_service.promotional_consent_active("user_402")


def test_erasure_waits_for_manual_action_and_is_idempotent(workspace):
    client = workspace["client"]
    login(client, "admin")
    created = client.post(
        "/api/erasure-requests",
        json={"customer_id": "user_402", "request_type": "erasure"},
    ).get_json()

    response = client.post(f"/api/erasure-requests/{created['id']}/process")

    assert response.status_code == 200
    assert response.get_json()["status"] == "manual_action_required"
    operations = client.get(
        f"/api/erasure-requests/{created['id']}/operations"
    ).get_json()["items"]
    assert len(operations) == 6
    assert next(item for item in operations if item["data_location_id"] == "main_database")["status"] == "pending"
    assert workspace["adapters"].customer("user_402") is not None

    attempts = {item["id"]: item["attempts"] for item in operations}
    client.post(f"/api/erasure-requests/{created['id']}/process")
    repeated = client.get(
        f"/api/erasure-requests/{created['id']}/operations"
    ).get_json()["items"]
    assert len(repeated) == 6
    assert {item["id"]: item["attempts"] for item in repeated} == attempts

    external = next(item for item in repeated if item["data_location_id"] == "third_party")
    resolved = client.post(
        f"/api/deletion-operations/{external['id']}/resolve",
        json={"note": "VENDOR-4921"},
    )
    assert resolved.status_code == 200
    assert workspace["adapters"].customer("user_402") is None

    final_request = client.get(f"/api/erasure-requests/{created['id']}").get_json()
    assert final_request["status"] == "completed"
    assert "customer_id" not in final_request
    assert final_request["customer_ref"]
    assert all(
        "customer_id" not in consent
        for consent in workspace["store"].list("consent_records")
    )
    login(client, "customer")
    retained = client.get("/api/consents/user_402")
    assert retained.status_code == 200
    assert len(retained.get_json()["items"]) == 5
    assert client.patch(
        "/api/consents/user_402:promotional_messages/withdraw"
    ).status_code == 410
    connection = sqlite3.connect(str(workspace["seed_app"] / "shop.db"))
    try:
        assert connection.execute(
            "SELECT COUNT(*) FROM users WHERE id='user_402'"
        ).fetchone()[0] == 0
        assert connection.execute(
            "SELECT COUNT(*) FROM orders WHERE user_id='user_402'"
        ).fetchone()[0] == 0
        assert connection.execute(
            "SELECT COUNT(*) FROM tickets WHERE user_id='user_402'"
        ).fetchone()[0] == 0
        assert connection.execute(
            "SELECT COUNT(*) FROM marketing_list WHERE email='ananya.kulkarni402@example.com'"
        ).fetchone()[0] == 0
    finally:
        connection.close()
    cache = json.loads(
        (workspace["seed_app"] / "data" / "cache" / "session_cache.json").read_text()
    )
    assert "user_402" not in cache
    for path in (workspace["seed_app"] / "data" / "analytics").glob("events_*.json"):
        assert all(
            event.get("user") != "user_402"
            for event in json.loads(path.read_text())
        )
    backup = json.loads(
        (workspace["seed_app"] / "data" / "backups" / "users_backup_2026-10-31.json").read_text()
    )
    export = json.loads(
        (workspace["seed_app"] / "data" / "exports" / "orders_export_2026-11.json").read_text()
    )
    assert all(user["id"] != "user_402" for user in backup)
    assert all(order["user_id"] != "user_402" for order in export)
    for path in (workspace["seed_app"] / "logs").glob("*.log"):
        contents = path.read_text()
        assert "user_402" not in contents
        assert "ananya.kulkarni402@example.com" not in contents
        assert "9999912402" not in contents


def test_erasure_retries_failed_adapter_without_losing_source_identity(workspace):
    original_delete = workspace["adapters"].delete
    state = {"failed": False}

    def fail_cache_once(location_id, customer_id, user_snapshot=None):
        if location_id == "cache" and not state["failed"]:
            state["failed"] = True
            raise OSError("temporary adapter failure")
        return original_delete(location_id, customer_id, user_snapshot)

    workspace["adapters"].delete = fail_cache_once
    client = workspace["client"]
    login(client, "admin")
    request_id = client.post(
        "/api/erasure-requests",
        json={"customer_id": "user_402"},
    ).get_json()["id"]

    first = client.post(f"/api/erasure-requests/{request_id}/process")
    assert first.get_json()["status"] == "partially_completed"
    assert workspace["adapters"].customer("user_402") is not None

    retry = client.post(f"/api/erasure-requests/{request_id}/retry")
    assert retry.get_json()["status"] == "manual_action_required"
    operations = client.get(
        f"/api/erasure-requests/{request_id}/operations"
    ).get_json()["items"]
    cache = next(item for item in operations if item["data_location_id"] == "cache")
    assert cache["status"] == "completed"
    assert cache["attempts"] == 2
    assert workspace["adapters"].customer("user_402") is not None


def test_audit_and_evidence_do_not_contain_contact_data(workspace):
    client = workspace["client"]
    login(client, "admin")
    created = client.post(
        "/api/erasure-requests", json={"customer_id": "user_402"}
    ).get_json()
    client.post(f"/api/erasure-requests/{created['id']}/process")
    operations = client.get(
        f"/api/erasure-requests/{created['id']}/operations"
    ).get_json()["items"]
    external = next(item for item in operations if item["data_location_id"] == "third_party")
    client.post(
        f"/api/deletion-operations/{external['id']}/resolve",
        json={"note": "TICKET-882"},
    )

    audit = client.get("/api/audit-events").get_json()["items"]
    audit_text = json.dumps(audit)
    report_response = client.get("/api/reports/erasure/download")
    report = report_response.get_data(as_text=True)
    for private_value in (
        "Ananya Kulkarni",
        "ananya.kulkarni402@example.com",
        "9999912402",
    ):
        assert private_value not in audit_text
        assert private_value not in report


def test_firebase_token_role_is_verified_and_unknown_role_is_rejected(workspace):
    class FakeAuth:
        def verify_id_token(self, token):
            return {"uid": "firebase-user", "role": token}

    from app import create_app

    app = create_app(
        test_config={
            "TESTING": True,
            "DEMO_MODE": False,
            "STORAGE_MODE": "sqlite_demo",
            "SEED_APP": str(workspace["seed_app"]),
            "STATE_DB": str(workspace["state_db"]),
            "SECRET_KEY": "test-key",
        },
        store=workspace["store"],
        adapters=workspace["adapters"],
        firebase={"auth": FakeAuth()},
    )
    client = app.test_client()

    assert client.get(
        "/api/auth/me", headers={"Authorization": "Bearer admin"}
    ).status_code == 200
    assert client.get(
        "/api/auth/me", headers={"Authorization": "Bearer superuser"}
    ).status_code == 401


def test_firebase_registration_only_maps_verified_seed_customers(workspace):
    class FakeAuth:
        assigned_claims = None

        def verify_id_token(self, _token):
            return {
                "uid": "new-customer",
                "email": "ananya.kulkarni402@example.com",
                "email_verified": True,
            }

        def set_custom_user_claims(self, uid, claims):
            self.assigned_claims = (uid, claims)

    from app import create_app

    auth = FakeAuth()
    app = create_app(
        test_config={
            "TESTING": True,
            "DEMO_MODE": False,
            "STORAGE_MODE": "sqlite_demo",
            "SEED_APP": str(workspace["seed_app"]),
            "STATE_DB": str(workspace["state_db"]),
            "SECRET_KEY": "test-key",
        },
        store=workspace["store"],
        adapters=workspace["adapters"],
        firebase={"auth": auth},
    )

    response = app.test_client().post(
        "/api/auth/provision-customer",
        headers={"Authorization": "Bearer verified-token"},
    )

    assert response.status_code == 200
    assert auth.assigned_claims == (
        "new-customer",
        {
            "role": "customer",
            "customer_id": "user_402",
            "business_id": "raju-online-clothing",
        },
    )
