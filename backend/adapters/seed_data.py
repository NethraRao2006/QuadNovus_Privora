import json
import re
import sqlite3
from pathlib import Path


LOCATION_DEFINITIONS = [
    {
        "id": "main_database",
        "name": "Main Database",
        "type": "database",
        "description": "Customer, order, support-ticket and marketing records in the seed SQLite database.",
        "categories": ["identity", "contact", "orders", "support"],
        "capability": "automated",
    },
    {
        "id": "cache",
        "name": "Session Cache",
        "type": "cache",
        "description": "Cached customer profile and cart snapshots.",
        "categories": ["identity", "contact", "behavior"],
        "capability": "automated",
    },
    {
        "id": "application_logs",
        "name": "Application Logs",
        "type": "logs",
        "description": "Operational logs with personal information in structured and free-text fields.",
        "categories": ["identity", "contact", "support"],
        "capability": "sanitization",
    },
    {
        "id": "analytics",
        "name": "Analytics Events",
        "type": "analytics",
        "description": "Monthly event records with user references and phone-format hints.",
        "categories": ["behavior", "contact", "location"],
        "capability": "automated",
    },
    {
        "id": "backups_exports",
        "name": "Backups and Exports",
        "type": "backup",
        "description": "User backup and order export files; backup removal is recorded for evidence.",
        "categories": ["identity", "contact", "orders"],
        "capability": "automated",
    },
    {
        "id": "third_party",
        "name": "Third-Party Services",
        "type": "third_party",
        "description": "External SMS/marketing providers require an operator-confirmed deletion.",
        "categories": ["contact", "marketing"],
        "capability": "manual",
    },
]


def _read_json(path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=1, ensure_ascii=False)
    temporary.replace(path)


def _user(seed_app, customer_id):
    connection = sqlite3.connect(str(seed_app / "shop.db"))
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            "SELECT * FROM users WHERE id=?", (customer_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


class SeedDataAdapters:
    def __init__(self, seed_app):
        self.seed_app = Path(seed_app).resolve()
        self._verify_seed_root()

    def _verify_seed_root(self):
        expected = (self.seed_app / "shop.db").resolve()
        if not expected.is_file() or self.seed_app.name != "seed_app":
            raise RuntimeError("The configured seed-app directory is invalid.")

    def customer(self, customer_id):
        return _user(self.seed_app, customer_id)

    def customers(self):
        connection = sqlite3.connect(str(self.seed_app / "shop.db"))
        connection.row_factory = sqlite3.Row
        try:
            return [dict(row) for row in connection.execute(
                "SELECT id,name,email,phone,city,created_at FROM users ORDER BY name"
            )]
        finally:
            connection.close()

    def customer_by_email(self, email):
        connection = sqlite3.connect(str(self.seed_app / "shop.db"))
        connection.row_factory = sqlite3.Row
        try:
            row = connection.execute(
                "SELECT id,name,email FROM users WHERE lower(email)=lower(?)",
                (email.strip(),),
            ).fetchone()
            return dict(row) if row else None
        finally:
            connection.close()

    def records_for(self, location_id, customer_id):
        user = self.customer(customer_id)
        if not user:
            return 0
        if location_id == "main_database":
            connection = sqlite3.connect(str(self.seed_app / "shop.db"))
            try:
                orders = connection.execute(
                    "SELECT COUNT(*) FROM orders WHERE user_id=?", (customer_id,)
                ).fetchone()[0]
                tickets = connection.execute(
                    "SELECT COUNT(*) FROM tickets WHERE user_id=?", (customer_id,)
                ).fetchone()[0]
                marketing = connection.execute(
                    "SELECT COUNT(*) FROM marketing_list WHERE email=?", (user["email"],)
                ).fetchone()[0]
                return 1 + orders + tickets + marketing
            finally:
                connection.close()
        if location_id == "cache":
            values = _read_json(self.seed_app / "data" / "cache" / "session_cache.json")
            return int(customer_id in values)
        if location_id == "analytics":
            count = 0
            for path in (self.seed_app / "data" / "analytics").glob("events_*.json"):
                count += sum(event.get("user") == customer_id for event in _read_json(path))
            return count
        if location_id == "backups_exports":
            backup = _read_json(self.seed_app / "data" / "backups" / "users_backup_2026-10-31.json")
            orders = _read_json(self.seed_app / "data" / "exports" / "orders_export_2026-11.json")
            return sum(row.get("id") == customer_id for row in backup) + sum(
                row.get("user_id") == customer_id for row in orders
            )
        if location_id == "application_logs":
            marker = customer_id
            count = 0
            for path in (self.seed_app / "logs").glob("*.log"):
                count += sum(marker in line for line in path.read_text(
                    encoding="utf-8", errors="replace"
                ).splitlines())
            return count
        return 0

    def delete(self, location_id, customer_id, user_snapshot=None):
        user = user_snapshot or self.customer(customer_id)
        if location_id == "third_party":
            return {
                "status": "manual_action_required",
                "records_affected": 0,
                "message": "Confirm deletion with the external provider.",
            }
        if location_id.startswith("custom_"):
            return {
                "status": "manual_action_required",
                "records_affected": 0,
                "message": "Confirm deletion with the location owner.",
            }
        if not user:
            return {"status": "completed", "records_affected": 0}
        if location_id == "main_database":
            connection = sqlite3.connect(str(self.seed_app / "shop.db"))
            try:
                connection.execute("PRAGMA foreign_keys=ON")
                with connection:
                    orders = connection.execute(
                        "DELETE FROM orders WHERE user_id=?", (customer_id,)
                    ).rowcount
                    tickets = connection.execute(
                        "DELETE FROM tickets WHERE user_id=?", (customer_id,)
                    ).rowcount
                    marketing = connection.execute(
                        "DELETE FROM marketing_list WHERE email=?", (user["email"],)
                    ).rowcount
                    customers = connection.execute(
                        "DELETE FROM users WHERE id=?", (customer_id,)
                    ).rowcount
                return {
                    "status": "completed",
                    "records_affected": customers + orders + tickets + marketing,
                }
            finally:
                connection.close()
        if location_id == "cache":
            path = self.seed_app / "data" / "cache" / "session_cache.json"
            values = _read_json(path)
            affected = int(values.pop(customer_id, None) is not None)
            _write_json(path, values)
            return {"status": "completed", "records_affected": affected}
        if location_id == "analytics":
            affected = 0
            for path in (self.seed_app / "data" / "analytics").glob("events_*.json"):
                events = _read_json(path)
                remaining = [event for event in events if event.get("user") != customer_id]
                affected += len(events) - len(remaining)
                if len(remaining) != len(events):
                    _write_json(path, remaining)
            return {"status": "completed", "records_affected": affected}
        if location_id == "backups_exports":
            backup_path = self.seed_app / "data" / "backups" / "users_backup_2026-10-31.json"
            export_path = self.seed_app / "data" / "exports" / "orders_export_2026-11.json"
            backup = _read_json(backup_path)
            orders = _read_json(export_path)
            filtered_backup = [row for row in backup if row.get("id") != customer_id]
            filtered_orders = [row for row in orders if row.get("user_id") != customer_id]
            affected = len(backup) - len(filtered_backup) + len(orders) - len(filtered_orders)
            if len(filtered_backup) != len(backup):
                _write_json(backup_path, filtered_backup)
            if len(filtered_orders) != len(orders):
                _write_json(export_path, filtered_orders)
            return {"status": "completed", "records_affected": affected}
        if location_id == "application_logs":
            personal_values = {
                user["id"],
                user["name"],
                user["email"],
                user["phone"],
                user["address"],
            }
            personal_values.update(
                {
                    "+91 " + user["phone"][:5] + " " + user["phone"][5:],
                    "0" + user["phone"][:5] + "-" + user["phone"][5:],
                    "+91-" + user["phone"],
                }
            )
            replacements = [
                (re.compile(re.escape(value), re.IGNORECASE), "[REDACTED]")
                for value in sorted(personal_values, key=len, reverse=True)
                if value
            ]
            affected = 0
            for path in (self.seed_app / "logs").glob("*.log"):
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
                sanitized = []
                changed = False
                for line in lines:
                    updated = line
                    if customer_id in line:
                        for pattern, replacement in replacements:
                            updated = pattern.sub(replacement, updated)
                        changed = changed or updated != line
                        affected += int(updated != line)
                    sanitized.append(updated)
                if changed:
                    temporary = path.with_suffix(path.suffix + ".tmp")
                    temporary.write_text("\n".join(sanitized) + "\n", encoding="utf-8")
                    temporary.replace(path)
            return {"status": "completed", "records_affected": affected}
        raise ValueError("Unknown data location.")

    def inventory(self):
        locations = []
        for definition in LOCATION_DEFINITIONS:
            if definition["id"] == "main_database":
                connection = sqlite3.connect(str(self.seed_app / "shop.db"))
                try:
                    counts = connection.execute(
                        """SELECT
                            (SELECT COUNT(*) FROM users) +
                            (SELECT COUNT(*) FROM orders) +
                            (SELECT COUNT(*) FROM tickets) +
                            (SELECT COUNT(*) FROM marketing_list)"""
                    ).fetchone()
                    count = counts[0]
                finally:
                    connection.close()
            elif definition["id"] == "cache":
                count = len(_read_json(self.seed_app / "data" / "cache" / "session_cache.json"))
            elif definition["id"] == "analytics":
                count = sum(
                    len(_read_json(path))
                    for path in (self.seed_app / "data" / "analytics").glob("events_*.json")
                )
            elif definition["id"] == "backups_exports":
                count = len(_read_json(
                    self.seed_app / "data" / "backups" / "users_backup_2026-10-31.json"
                )) + len(_read_json(
                    self.seed_app / "data" / "exports" / "orders_export_2026-11.json"
                ))
            elif definition["id"] == "application_logs":
                count = sum(
                    len(path.read_text(encoding="utf-8", errors="replace").splitlines())
                    for path in (self.seed_app / "logs").glob("*.log")
                )
            else:
                count = 0
            locations.append({
                **definition,
                "connection_status": "connected" if definition["id"] != "third_party" else "manual",
                "record_count": count,
                "last_synchronized": None,
                "simulated": definition["id"] == "third_party",
            })
        return locations

