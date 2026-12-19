import functools
import hashlib
import io
import os
import re
from pathlib import Path

from flask import Flask, jsonify, request, send_file, session
from flask_cors import CORS

if __package__:
    from .adapters.seed_data import SeedDataAdapters
    from .config import (
        ALLOWED_ORIGINS,
        DEMO_MODE,
        FIREBASE_STORAGE_BUCKET,
        SECRET_KEY,
        SEED_APP,
        STATE_DB,
        STORAGE_MODE,
    )
    from .firebase_config import initialize_firebase
    from .services.privacy_service import PrivacyService, add_audit, now
    from .store import FirestoreStore, SQLiteStore
else:
    from adapters.seed_data import SeedDataAdapters
    from config import (
        ALLOWED_ORIGINS,
        DEMO_MODE,
        FIREBASE_STORAGE_BUCKET,
        SECRET_KEY,
        SEED_APP,
        STATE_DB,
        STORAGE_MODE,
    )
    from firebase_config import initialize_firebase
    from services.privacy_service import PrivacyService, add_audit, now
    from store import FirestoreStore, SQLiteStore


ALLOWED_ROLES = {"admin", "auditor", "customer"}


def create_app(test_config=None, store=None, adapters=None, firebase=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=SECRET_KEY,
        DEMO_MODE=DEMO_MODE,
        STORAGE_MODE=STORAGE_MODE,
        SEED_APP=str(SEED_APP),
        STATE_DB=str(STATE_DB),
        FIREBASE_STORAGE_BUCKET=FIREBASE_STORAGE_BUCKET,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=not DEMO_MODE,
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    app.config["SESSION_COOKIE_SECURE"] = not app.config["DEMO_MODE"]
    if app.config["STORAGE_MODE"] not in {"sqlite_demo", "firestore"}:
        raise RuntimeError("CONSENTTRACE_STORAGE must be sqlite_demo or firestore.")
    if app.config["STORAGE_MODE"] == "firestore" and app.config["DEMO_MODE"]:
        raise RuntimeError("Demo authentication cannot be enabled with Firestore storage.")
    if (
        not app.config["DEMO_MODE"]
        and app.config["SECRET_KEY"] == "local-demo-only-change-before-deploy"
    ):
        raise RuntimeError("Set a strong CONSENTTRACE_SECRET_KEY before deployment.")

    firebase_services = firebase
    if store is None:
        if app.config["STORAGE_MODE"] == "firestore":
            firebase_services = firebase_services or initialize_firebase(
                app.config["FIREBASE_STORAGE_BUCKET"]
            )
            store = FirestoreStore(firebase_services["firestore"])
        else:
            Path(app.config["STATE_DB"]).parent.mkdir(parents=True, exist_ok=True)
            store = SQLiteStore(app.config["STATE_DB"])
    adapters = adapters or SeedDataAdapters(app.config["SEED_APP"])
    service = PrivacyService(store, adapters)
    app.extensions["privacy_store"] = store
    app.extensions["privacy_service"] = service
    app.extensions["firebase_services"] = firebase_services
    CORS(app, origins=ALLOWED_ORIGINS, supports_credentials=True)

    def error(message, status):
        return jsonify({"error": message}), status

    def json_object():
        body = request.get_json(silent=True)
        return body if isinstance(body, dict) else None

    def principal():
        if session.get("principal"):
            return session["principal"]
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return None
        if not app.extensions["firebase_services"]:
            return None
        try:
            claims = app.extensions["firebase_services"]["auth"].verify_id_token(
                header[7:]
            )
        except Exception:
            return None
        role = claims.get("role")
        if role not in ALLOWED_ROLES:
            return None
        return {
            "id": claims.get("uid"),
            "role": role,
            "customer_id": claims.get("customer_id"),
            "business_id": claims.get("business_id", "raju-online-clothing"),
        }

    def require_role(*roles):
        def decorate(handler):
            @functools.wraps(handler)
            def wrapped(*args, **kwargs):
                user = principal()
                if not user:
                    return error("Authentication required.", 401)
                if user["role"] not in roles:
                    return error("You are not authorized to perform this action.", 403)
                request.user = user
                return handler(*args, **kwargs)
            return wrapped
        return decorate

    def can_access_customer(user, customer_id):
        return user["role"] == "admin" or (
            user["role"] == "customer" and user.get("customer_id") == customer_id
        )

    def public_request(item, user):
        result = dict(item)
        if user["role"] == "auditor" and result.get("customer_id"):
            result["customer_ref"] = hashlib.sha256(
                result["customer_id"].encode()
            ).hexdigest()[:16]
            result.pop("customer_id", None)
        return result

    def request_belongs_to_customer(item, customer_id):
        if item.get("customer_id") == customer_id:
            return True
        reference = hashlib.sha256(customer_id.encode()).hexdigest()[:16]
        return item.get("customer_ref") == reference

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "storage": app.config["STORAGE_MODE"]})

    @app.get("/api/auth/session")
    def auth_session():
        return jsonify({"user": principal()})

    @app.post("/api/auth/demo-login")
    def demo_login():
        if not app.config["DEMO_MODE"]:
            return error("Demo authentication is disabled.", 404)
        body = json_object()
        if body is None:
            return error("A JSON object is required.", 400)
        role = body.get("role")
        if role not in ALLOWED_ROLES:
            return error("Choose a supported demo role.", 400)
        user = {
            "id": {
                "admin": "demo_admin",
                "auditor": "demo_auditor",
                "customer": "user_402",
            }[role],
            "role": role,
            "business_id": "raju-online-clothing",
        }
        if role == "customer":
            user["customer_id"] = "user_402"
        session.clear()
        session["principal"] = user
        return jsonify({"user": user})

    @app.post("/api/auth/logout")
    def logout():
        session.clear()
        return jsonify({"ok": True})

    @app.post("/api/auth/verify")
    def verify_auth():
        user = principal()
        if not user:
            return error("A valid Firebase ID token is required.", 401)
        return jsonify({"user": user})

    @app.post("/api/auth/provision-customer")
    def provision_customer():
        if app.config["DEMO_MODE"] or not app.extensions["firebase_services"]:
            return error("Firebase customer registration is not enabled.", 404)
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return error("A valid Firebase ID token is required.", 401)
        firebase_services = app.extensions["firebase_services"]
        try:
            claims = firebase_services["auth"].verify_id_token(header[7:])
        except Exception:
            return error("A valid Firebase ID token is required.", 401)
        role = claims.get("role")
        if role in ALLOWED_ROLES:
            return jsonify({"role": role, "customer_id": claims.get("customer_id")})
        if role is not None:
            return error("This account has no permitted workspace role.", 403)
        if not claims.get("email_verified") or not claims.get("email"):
            return error("Verify your email address before completing registration.", 403)
        customer = adapters.customer_by_email(claims["email"])
        if not customer:
            return error("No customer profile matches this verified email.", 403)
        firebase_services["auth"].set_custom_user_claims(claims["uid"], {
            "role": "customer",
            "customer_id": customer["id"],
            "business_id": "raju-online-clothing",
        })
        return jsonify({"role": "customer", "customer_id": customer["id"]})

    @app.get("/api/auth/me")
    @require_role(*ALLOWED_ROLES)
    def auth_me():
        return jsonify({"user": request.user})

    @app.get("/api/customers")
    @require_role("admin")
    def customers():
        try:
            page = max(1, int(request.args.get("page", "1")))
            page_size = min(100, max(1, int(request.args.get("limit", "25"))))
        except ValueError:
            return error("page and limit must be integers.", 400)
        rows = adapters.customers()
        start = (page - 1) * page_size
        return jsonify({
            "items": rows[start:start + page_size],
            "page": page,
            "limit": page_size,
            "total": len(rows),
        })

    @app.get("/api/customers/me")
    @require_role("customer")
    def customer_me():
        return customer_by_id(request.user["customer_id"])

    @app.get("/api/customers/<customer_id>")
    @require_role(*ALLOWED_ROLES)
    def customer_by_id(customer_id):
        if not can_access_customer(request.user, customer_id):
            return error("You are not authorized to view this customer.", 403)
        customer = service.customer(customer_id)
        if not customer:
            return error("Customer not found.", 404)
        return jsonify(customer)

    @app.get("/api/consents/<customer_id>")
    @require_role(*ALLOWED_ROLES)
    def get_consents(customer_id):
        if not can_access_customer(request.user, customer_id):
            return error("You are not authorized to view these consents.", 403)
        return jsonify({"items": service.consents(customer_id)})

    @app.post("/api/consents")
    @require_role("admin", "customer")
    def create_consent():
        body = json_object()
        if body is None:
            return error("A JSON object is required.", 400)
        customer_id = body.get("customer_id") or request.user.get("customer_id")
        if not customer_id or not can_access_customer(request.user, customer_id):
            return error("You are not authorized to change this consent.", 403)
        try:
            result = service.create_consent(
                customer_id, body.get("purpose"), body.get("status", "active")
            )
        except ValueError as exc:
            return error(str(exc), 400)
        except LookupError as exc:
            return error(str(exc), 404)
        add_audit(
            store, None, None, None, "consent_record_updated",
            result["status"], request.user,
        )
        return jsonify(result), 201

    @app.patch("/api/consents/<consent_id>/withdraw")
    @require_role("admin", "customer")
    def withdraw_consent(consent_id):
        record = store.get("consent_records", consent_id)
        if not record:
            return error("Consent record not found.", 404)
        customer_id = record.get("customer_id")
        if not customer_id:
            return error("This account's consent history is retained but can no longer be changed.", 410)
        if not can_access_customer(request.user, customer_id):
            return error("You are not authorized to change this consent.", 403)
        try:
            result = service.create_consent(customer_id, record["purpose"], "withdrawn")
        except ValueError as exc:
            return error(str(exc), 400)
        except LookupError as exc:
            return error(str(exc), 404)
        add_audit(
            store, None, None, None, "consent_withdrawn", "success", request.user
        )
        return jsonify(result)

    @app.get("/api/data-locations")
    @require_role("admin", "auditor")
    def get_locations():
        return jsonify({"items": service.locations()})

    @app.post("/api/data-locations")
    @require_role("admin")
    def add_location():
        body = json_object()
        if body is None:
            return error("A JSON object is required.", 400)
        name = body.get("name")
        if not isinstance(name, str) or not name.strip():
            return error("A location name is required.", 400)
        categories = body.get("categories", [])
        if not isinstance(categories, list) or len(categories) > 20 or any(
            not isinstance(category, str) or len(category) > 50
            for category in categories
        ):
            return error("categories must be a list of up to 20 short strings.", 400)
        location_type = body.get("type", "third_party")
        if location_type not in {
            "database", "cache", "logs", "analytics", "backup", "third_party"
        }:
            return error("Unsupported data-location type.", 400)
        location_id = "custom_" + os.urandom(6).hex()
        location = {
            "id": location_id,
            "name": name.strip()[:100],
            "type": location_type,
            "description": str(body.get("description", ""))[:500],
            "categories": categories,
            "capability": "manual",
            "connection_status": "manual",
            "record_count": 0,
            "business_id": request.user["business_id"],
            "enabled": True,
            "simulated": True,
            "created_at": now(),
        }
        store.put("data_locations", location_id, location, create_only=True)
        return jsonify(location), 201

    @app.put("/api/data-locations/<location_id>")
    @require_role("admin")
    def update_location(location_id):
        location = store.get("data_locations", location_id)
        if not location:
            return error("Data location not found.", 404)
        body = json_object()
        if body is None:
            return error("A JSON object is required.", 400)
        for field in ("name", "description", "categories"):
            if field in body:
                location[field] = body[field]
        if not isinstance(location.get("name"), str) or not location["name"].strip():
            return error("A location name is required.", 400)
        if len(location["name"]) > 100:
            return error("Location name must be 100 characters or fewer.", 400)
        if not isinstance(location.get("description", ""), str) or len(
            location.get("description", "")
        ) > 500:
            return error("Description must be 500 characters or fewer.", 400)
        categories = location.get("categories", [])
        if not isinstance(categories, list) or len(categories) > 20 or any(
            not isinstance(category, str) or len(category) > 50
            for category in categories
        ):
            return error("categories must be a list of up to 20 short strings.", 400)
        store.put("data_locations", location_id, location)
        return jsonify(location)

    @app.delete("/api/data-locations/<location_id>")
    @require_role("admin")
    def delete_location(location_id):
        if location_id in {item["id"] for item in adapters.inventory()}:
            return error("Built-in data locations cannot be removed.", 409)
        if not store.get("data_locations", location_id):
            return error("Data location not found.", 404)
        store.delete("data_locations", location_id)
        return jsonify({"ok": True})

    @app.post("/api/erasure-requests")
    @require_role("admin", "customer")
    def submit_request():
        body = json_object()
        if body is None:
            return error("A JSON object is required.", 400)
        customer_id = body.get("customer_id") or request.user.get("customer_id")
        if not customer_id or not can_access_customer(request.user, customer_id):
            return error("You are not authorized to request erasure for this customer.", 403)
        try:
            result = service.create_request(
                customer_id, body.get("request_type", "erasure"), request.user
            )
        except ValueError as exc:
            return error(str(exc), 400)
        except LookupError as exc:
            return error(str(exc), 404)
        return jsonify(result), 201

    @app.get("/api/erasure-requests")
    @require_role(*ALLOWED_ROLES)
    def list_requests():
        rows = store.list("erasure_requests")
        if request.user["role"] == "customer":
            rows = [
                item for item in rows
                if request_belongs_to_customer(item, request.user.get("customer_id", ""))
            ]
        rows.sort(key=lambda item: item.get("submitted_at", ""), reverse=True)
        return jsonify({"items": [public_request(item, request.user) for item in rows]})

    @app.get("/api/erasure-requests/<request_id>")
    @require_role(*ALLOWED_ROLES)
    def get_request(request_id):
        item = store.get("erasure_requests", request_id)
        if not item:
            return error("Erasure request not found.", 404)
        if request.user["role"] == "customer" and (
            not request_belongs_to_customer(item, request.user.get("customer_id", ""))
        ):
            return error("You are not authorized to view this request.", 403)
        return jsonify(public_request(item, request.user))

    @app.post("/api/erasure-requests/<request_id>/process")
    @require_role("admin")
    def process_request(request_id):
        try:
            return jsonify(service.process(request_id, request.user))
        except LookupError as exc:
            return error(str(exc), 404)

    @app.post("/api/erasure-requests/<request_id>/retry")
    @require_role("admin")
    def retry_request(request_id):
        try:
            return jsonify(service.process(request_id, request.user, retry=True))
        except LookupError as exc:
            return error(str(exc), 404)

    @app.get("/api/erasure-requests/<request_id>/operations")
    @require_role(*ALLOWED_ROLES)
    def get_operations(request_id):
        item = store.get("erasure_requests", request_id)
        if not item:
            return error("Erasure request not found.", 404)
        if request.user["role"] == "customer" and (
            not request_belongs_to_customer(item, request.user.get("customer_id", ""))
        ):
            return error("You are not authorized to view these operations.", 403)
        return jsonify({"items": service.request_operations(request_id)})

    @app.post("/api/deletion-operations/<operation_id>/resolve")
    @require_role("admin")
    def resolve_operation(operation_id):
        body = json_object()
        if body is None:
            return error("A JSON object is required.", 400)
        note = body.get("note")
        if not isinstance(note, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._:/-]{1,79}", note.strip()
        ):
            return error(
                "Enter a provider reference using 2-80 letters, numbers, or . _ : / - characters.",
                400,
            )
        try:
            return jsonify(service.resolve_operation(operation_id, request.user, note.strip()))
        except LookupError as exc:
            return error(str(exc), 404)

    @app.get("/api/audit-events")
    @require_role("admin", "auditor")
    def audit_events():
        rows = store.list("audit_events")
        request_id = request.args.get("request_id")
        if request_id:
            rows = [item for item in rows if item.get("request_id") == request_id]
        rows.sort(key=lambda item: item.get("timestamp", ""), reverse=True)
        return jsonify({"items": rows[:200]})

    @app.get("/api/audit-events/<request_id>")
    @require_role("admin", "auditor")
    def request_audit_events(request_id):
        if not store.get("erasure_requests", request_id):
            return error("Erasure request not found.", 404)
        rows = [
            item for item in store.list("audit_events")
            if item.get("request_id") == request_id
        ]
        rows.sort(key=lambda item: item.get("timestamp", ""))
        return jsonify({"items": rows})

    @app.get("/api/reports/overview")
    @require_role("admin", "auditor")
    def report_overview():
        overview = service.overview()
        if request.user["role"] == "auditor":
            overview["recent_requests"] = [
                public_request(item, request.user)
                for item in overview["recent_requests"]
            ]
        return jsonify(overview)

    @app.get("/api/reports/erasure")
    @require_role("admin", "auditor")
    def erasure_report():
        requests_list = store.list("erasure_requests")
        content = service.evidence_csv(requests_list)
        if app.config["STORAGE_MODE"] == "firestore":
            bucket = app.extensions["firebase_services"]["bucket"]
            if not bucket:
                return error("Firebase Storage is not configured.", 503)
            blob = bucket.blob(f"evidence/erasure-report-{now()[:10]}.csv")
            blob.upload_from_string(content, content_type="text/csv")
        response = send_file(
            io.BytesIO(content.encode("utf-8")),
            mimetype="text/csv",
            as_attachment=True,
            download_name="consenttrace-erasure-evidence.csv",
        )
        return response

    @app.get("/api/reports/erasure/download")
    @require_role("admin", "auditor")
    def download_erasure_report():
        if app.config["STORAGE_MODE"] != "firestore":
            content = service.evidence_csv(store.list("erasure_requests"))
            return send_file(
                io.BytesIO(content.encode("utf-8")),
                mimetype="text/csv",
                as_attachment=True,
                download_name="consenttrace-erasure-evidence.csv",
            )
        bucket = app.extensions["firebase_services"]["bucket"]
        if not bucket:
            return error("Firebase Storage is not configured.", 503)
        blobs = list(bucket.list_blobs(prefix="evidence/erasure-report-"))
        if not blobs:
            return error("No exported evidence report is available.", 404)
        blob = max(blobs, key=lambda item: item.time_created or 0)
        content = blob.download_as_bytes()
        return send_file(
            io.BytesIO(content),
            mimetype="text/csv",
            as_attachment=True,
            download_name="consenttrace-erasure-evidence.csv",
        )

    @app.errorhandler(413)
    def request_too_large(_error):
        return error("Request body is too large.", 413)

    return app


app = create_app()


if __name__ == "__main__":
    host = "127.0.0.1" if app.config["DEMO_MODE"] else "0.0.0.0"
    app.run(host=host, port=int(os.environ.get("PORT", "5000")), debug=False)

