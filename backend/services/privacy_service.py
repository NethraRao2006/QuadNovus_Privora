import csv
import hashlib
import io
import sqlite3
import uuid
from datetime import datetime, timezone

if __package__.startswith("backend."):
    from ..adapters.seed_data import LOCATION_DEFINITIONS
else:
    from adapters.seed_data import LOCATION_DEFINITIONS


CONSENT_PURPOSES = [
    "order_processing",
    "delivery_notifications",
    "promotional_messages",
    "personalized_recommendations",
    "analytics",
]


def now():
    return datetime.now(timezone.utc).isoformat()


def opaque_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def add_audit(store, request_id, operation_id, location_id, action, result, actor):
    event_id = opaque_id("audit")
    store.put("audit_events", event_id, {
        "id": event_id,
        "request_id": request_id,
        "operation_id": operation_id,
        "data_location_id": location_id,
        "action": action,
        "result": result,
        "timestamp": now(),
        "actor_role": actor.get("role", "system"),
        "evidence_reference": f"evidence:{request_id}:{operation_id or 'request'}",
    }, create_only=True)


class PrivacyService:
    def __init__(self, store, adapters):
        self.store = store
        self.adapters = adapters
        self._seed_defaults()

    def _seed_defaults(self):
        business = self.store.get("businesses", "raju-online-clothing")
        if not business:
            self.store.put("businesses", "raju-online-clothing", {
                "id": "raju-online-clothing",
                "name": "Raju's Online Clothing Store",
                "created_at": now(),
            })
        for definition in LOCATION_DEFINITIONS:
            if not self.store.get("data_locations", definition["id"]):
                self.store.put("data_locations", definition["id"], {
                    **definition,
                    "business_id": "raju-online-clothing",
                    "enabled": True,
                    "simulated": definition["id"] == "third_party",
                    "created_at": now(),
                })
        consents = self.store.list("consent_records")
        if not consents:
            customer = self.adapters.customer("user_402")
            if customer:
                for purpose in CONSENT_PURPOSES:
                    consent_id = f"user_402:{purpose}"
                    self.store.put("consent_records", consent_id, {
                        "id": consent_id,
                        "customer_id": "user_402",
                        "business_id": "raju-online-clothing",
                        "purpose": purpose,
                        "status": "active",
                        "history": [{
                            "status": "active",
                            "timestamp": now(),
                            "actor": "customer",
                        }],
                        "updated_at": now(),
                    })

    def locations(self):
        live = {item["id"]: item for item in self.adapters.inventory()}
        configured = self.store.list("data_locations")
        merged = []
        for location in configured:
            if location.get("enabled", True):
                data = live.get(location["id"])
                merged.append({**location, **(data or {
                    "connection_status": "manual",
                    "record_count": 0,
                    "last_synchronized": None,
                    "simulated": True,
                })})
        return merged

    def customer(self, customer_id):
        return self.adapters.customer(customer_id)

    def consents(self, customer_id):
        customer_ref = hashlib.sha256(customer_id.encode()).hexdigest()[:16]
        return [
            item for item in self.store.list("consent_records")
            if item.get("customer_id") == customer_id
            or item.get("customer_ref") == customer_ref
        ]

    def create_consent(self, customer_id, purpose, status="active"):
        if purpose not in CONSENT_PURPOSES:
            raise ValueError("Unsupported consent purpose.")
        if status not in {"active", "withdrawn"}:
            raise ValueError("Consent status must be active or withdrawn.")
        if purpose in {"order_processing", "delivery_notifications"} and status == "withdrawn":
            raise ValueError("Essential service permissions cannot be withdrawn here.")
        if not self.adapters.customer(customer_id):
            raise LookupError("Customer profile is not available.")
        consent_id = f"{customer_id}:{purpose}"
        old = self.store.get("consent_records", consent_id)
        history = old.get("history", []) if old else []
        timestamp = now()
        history.append({"status": status, "timestamp": timestamp, "actor": "customer"})
        return self.store.put("consent_records", consent_id, {
            "id": consent_id,
            "customer_id": customer_id,
            "business_id": "raju-online-clothing",
            "purpose": purpose,
            "status": status,
            "history": history,
            "updated_at": timestamp,
        })

    def create_request(self, customer_id, request_type, actor):
        if request_type not in {"erasure", "consent_withdrawal"}:
            raise ValueError("Unsupported request type.")
        if not self.adapters.customer(customer_id):
            raise LookupError("Customer not found.")
        request_id = opaque_id("ER")
        request = {
            "id": request_id,
            "customer_id": customer_id,
            "business_id": "raju-online-clothing",
            "request_type": request_type,
            "submitted_at": now(),
            "status": "submitted",
            "completion_info": None,
        }
        self.store.put("erasure_requests", request_id, request, create_only=True)
        add_audit(self.store, request_id, None, None, "request_submitted", "success", actor)
        return request

    def request_operations(self, request_id):
        return sorted(
            [item for item in self.store.list("deletion_operations")
             if item.get("request_id") == request_id],
            key=lambda item: item.get("data_location_id", ""),
        )

    def request_status(self, operations):
        if not operations:
            return "submitted"
        statuses = {operation["status"] for operation in operations}
        if statuses == {"completed"}:
            return "completed"
        if "failed" in statuses:
            if "completed" in statuses or len(statuses) > 1:
                return "partially_completed"
            return "failed"
        if "manual_action_required" in statuses:
            return "manual_action_required"
        if "pending" in statuses or "processing" in statuses:
            return "processing"
        return "partially_completed"

    def _anonymize_customer_consents(self, customer_id):
        customer_ref = hashlib.sha256(customer_id.encode()).hexdigest()[:16]
        for consent in self.consents(customer_id):
            consent.pop("customer_id", None)
            consent["customer_ref"] = customer_ref
            self.store.put("consent_records", consent["id"], consent)

    def process(self, request_id, actor, retry=False):
        request = self.store.get("erasure_requests", request_id)
        if not request:
            raise LookupError("Erasure request not found.")
        if request.get("status") in {"rejected", "completed"}:
            return request
        customer_id = request.get("customer_id")
        snapshot = self.adapters.customer(customer_id) if customer_id else None
        if not snapshot and not request.get("customer_ref"):
            raise LookupError("Customer record is unavailable for this request.")
        locations = [item for item in self.locations() if item.get("enabled", True)]
        locations.sort(key=lambda item: item["id"] == "main_database")
        existing = {
            item["data_location_id"]: item
            for item in self.request_operations(request_id)
        }
        request["status"] = "processing"
        self.store.put("erasure_requests", request_id, request)
        for location in locations:
            location_id = location["id"]
            operation = existing.get(location_id)
            operation_id = (
                operation["id"] if operation else hashlib.sha256(
                    f"{request_id}:{location_id}".encode()
                ).hexdigest()[:20]
            )
            if operation and operation["status"] in {
                "completed", "manual_action_required"
            }:
                continue
            if operation and operation["status"] == "failed" and not retry:
                continue
            if location_id == "main_database":
                unresolved = [
                    item for item in self.request_operations(request_id)
                    if item["data_location_id"] != "main_database"
                    and item["status"] != "completed"
                ]
                if unresolved:
                    if not operation:
                        operation = {
                            "id": operation_id,
                            "request_id": request_id,
                            "data_location_id": location_id,
                            "status": "pending",
                            "attempts": 0,
                            "started_at": None,
                            "completed_at": None,
                            "records_affected": 0,
                            "error_code": None,
                        }
                        self.store.put("deletion_operations", operation_id, operation)
                        existing[location_id] = operation
                    continue
            timestamp = now()
            operation = {
                "id": operation_id,
                "request_id": request_id,
                "data_location_id": location_id,
                "data_location_name": location["name"],
                "status": "processing",
                "attempts": 0,
                "started_at": timestamp,
                "completed_at": None,
                "records_affected": 0,
                "error_code": None,
            }
            operation = self.store.claim_operation(operation, retry=retry)
            if not operation:
                continue
            existing[location_id] = operation
            add_audit(
                self.store, request_id, operation_id, location_id,
                "deletion_started", "processing", actor,
            )
            try:
                result = self.adapters.delete(location_id, customer_id, snapshot)
                operation.update({
                    "status": result["status"],
                    "records_affected": result.get("records_affected", 0),
                    "completed_at": now(),
                })
                if result.get("message"):
                    operation["resolution_note"] = result["message"]
                self.store.put("deletion_operations", operation_id, operation)
                add_audit(
                    self.store, request_id, operation_id, location_id,
                    "deletion_finished", operation["status"], actor,
                )
            except (OSError, sqlite3.Error) as exc:
                operation.update({
                    "status": "failed",
                    "completed_at": now(),
                    "error_code": type(exc).__name__,
                })
                self.store.put("deletion_operations", operation_id, operation)
                add_audit(
                    self.store, request_id, operation_id, location_id,
                    "deletion_failed", operation["error_code"], actor,
                )
            except ValueError as exc:
                operation.update({
                    "status": "failed",
                    "completed_at": now(),
                    "error_code": "adapter_error",
                })
                self.store.put("deletion_operations", operation_id, operation)
                add_audit(
                    self.store, request_id, operation_id, location_id,
                    "deletion_failed", operation["error_code"], actor,
                )
        operations = self.request_operations(request_id)
        request["status"] = self.request_status(operations)
        request["updated_at"] = now()
        if request["status"] == "completed":
            request["completion_info"] = {
                "completed_at": request["updated_at"],
                "operations_completed": len(operations),
            }
            if customer_id:
                request["customer_ref"] = hashlib.sha256(
                    customer_id.encode()
                ).hexdigest()[:16]
                request.pop("customer_id", None)
                self._anonymize_customer_consents(customer_id)
        self.store.put("erasure_requests", request_id, request)
        return request

    def resolve_operation(self, operation_id, actor, note):
        operation = next(
            (item for item in self.store.list("deletion_operations")
             if item["id"] == operation_id),
            None,
        )
        if not operation:
            raise LookupError("Deletion operation not found.")
        if operation["status"] == "completed":
            return operation
        operation["status"] = "completed"
        operation["completed_at"] = now()
        operation["resolution_reference"] = hashlib.sha256(
            note.encode()
        ).hexdigest()[:16]
        self.store.put("deletion_operations", operation_id, operation)
        add_audit(
            self.store,
            operation["request_id"],
            operation_id,
            operation["data_location_id"],
            "manual_action_confirmed",
            "completed",
            actor,
        )
        request_id = operation["request_id"]
        request = self.store.get("erasure_requests", request_id)
        operations = self.request_operations(request_id)
        request["status"] = self.request_status(operations)
        request["updated_at"] = now()
        if request["status"] == "completed":
            request["completion_info"] = {
                "completed_at": request["updated_at"],
                "operations_completed": len(operations),
            }
            customer_id = request.pop("customer_id", None)
            if customer_id:
                request["customer_ref"] = hashlib.sha256(
                    customer_id.encode()
                ).hexdigest()[:16]
                self._anonymize_customer_consents(customer_id)
        self.store.put("erasure_requests", request_id, request)
        if request["status"] != "completed" and any(
            item["status"] == "pending" and item["data_location_id"] == "main_database"
            for item in operations
        ):
            self.process(request_id, actor)
            return next(
                item for item in self.request_operations(request_id)
                if item["id"] == operation_id
            )
        return operation

    def overview(self):
        requests = self.store.list("erasure_requests")
        operations = self.store.list("deletion_operations")
        return {
            "total_customers": len(self.adapters.customers()),
            "active_consents": sum(
                item.get("status") == "active"
                for item in self.store.list("consent_records")
            ),
            "pending_requests": sum(
                item.get("status") not in {"completed", "rejected"}
                for item in requests
            ),
            "completed_requests": sum(item.get("status") == "completed" for item in requests),
            "failed_operations": sum(item.get("status") == "failed" for item in operations),
            "registered_locations": len(self.locations()),
            "recent_requests": sorted(
                requests, key=lambda item: item.get("submitted_at", ""), reverse=True
            )[:6],
            "operation_statuses": {
                status: sum(item.get("status") == status for item in operations)
                for status in ("completed", "failed", "pending", "manual_action_required")
            },
        }

    def evidence_csv(self, requests):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "request_id", "request_type", "status", "submitted_at",
            "operation_id", "data_location_id", "operation_status",
            "attempts", "records_affected", "completed_at",
        ])
        for request in requests:
            operations = self.request_operations(request["id"])
            if not operations:
                writer.writerow([
                    request["id"], request["request_type"], request["status"],
                    request["submitted_at"], "", "", "", "", "", "",
                ])
            for operation in operations:
                writer.writerow([
                    request["id"], request["request_type"], request["status"],
                    request["submitted_at"], operation["id"],
                    operation["data_location_id"], operation["status"],
                    operation.get("attempts", 0), operation.get("records_affected", 0),
                    operation.get("completed_at", ""),
                ])
        return output.getvalue()
