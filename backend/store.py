import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class SQLiteStore:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)

    def _connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute(
            """CREATE TABLE IF NOT EXISTS documents (
                collection TEXT NOT NULL,
                document_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (collection, document_id)
            )"""
        )
        return connection

    def get(self, collection, document_id):
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM documents WHERE collection=? AND document_id=?",
                (collection, str(document_id)),
            ).fetchone()
        return json.loads(row["payload"]) if row else None

    def list(self, collection):
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM documents WHERE collection=? ORDER BY updated_at DESC",
                (collection,),
            ).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def put(self, collection, document_id, value, *, create_only=False):
        timestamp = datetime.now(timezone.utc).isoformat()
        payload = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
        with self._connect() as connection:
            if create_only:
                connection.execute(
                    "INSERT INTO documents(collection,document_id,payload,updated_at) VALUES(?,?,?,?)",
                    (collection, str(document_id), payload, timestamp),
                )
            else:
                connection.execute(
                    """INSERT INTO documents(collection,document_id,payload,updated_at)
                       VALUES(?,?,?,?) ON CONFLICT(collection,document_id)
                       DO UPDATE SET payload=excluded.payload,updated_at=excluded.updated_at""",
                    (collection, str(document_id), payload, timestamp),
                )
        return value

    def claim_operation(self, operation, *, retry):
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT payload FROM documents WHERE collection=? AND document_id=?",
                ("deletion_operations", operation["id"]),
            ).fetchone()
            existing = json.loads(row["payload"]) if row else None
            if existing and existing["status"] in {
                "completed", "manual_action_required", "processing"
            }:
                return None
            if existing and existing["status"] == "failed" and not retry:
                return None
            operation["attempts"] = (existing or {}).get("attempts", 0) + 1
            connection.execute(
                """INSERT INTO documents(collection,document_id,payload,updated_at)
                   VALUES(?,?,?,?) ON CONFLICT(collection,document_id)
                   DO UPDATE SET payload=excluded.payload,updated_at=excluded.updated_at""",
                (
                    "deletion_operations",
                    operation["id"],
                    json.dumps(operation, separators=(",", ":"), ensure_ascii=False),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        return operation

    def delete(self, collection, document_id):
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM documents WHERE collection=? AND document_id=?",
                (collection, str(document_id)),
            )

    def clear(self):
        with self._connect() as connection:
            connection.execute("DELETE FROM documents")


class FirestoreStore:
    def __init__(self, client):
        self.client = client

    def get(self, collection, document_id):
        snapshot = self.client.collection(collection).document(str(document_id)).get()
        return snapshot.to_dict() if snapshot.exists else None

    def list(self, collection):
        return [snapshot.to_dict() for snapshot in self.client.collection(collection).stream()]

    def put(self, collection, document_id, value, *, create_only=False):
        reference = self.client.collection(collection).document(str(document_id))
        if create_only:
            reference.create(value)
        else:
            reference.set(value)
        return value

    def claim_operation(self, operation, *, retry):
        from firebase_admin import firestore

        reference = self.client.collection("deletion_operations").document(
            operation["id"]
        )
        transaction = self.client.transaction()

        @firestore.transactional
        def claim(transaction):
            snapshot = reference.get(transaction=transaction)
            existing = snapshot.to_dict() if snapshot.exists else None
            if existing and existing["status"] in {
                "completed", "manual_action_required", "processing"
            }:
                return None
            if existing and existing["status"] == "failed" and not retry:
                return None
            operation["attempts"] = (existing or {}).get("attempts", 0) + 1
            transaction.set(reference, operation)
            return operation

        return claim(transaction)

    def delete(self, collection, document_id):
        self.client.collection(collection).document(str(document_id)).delete()

    def clear(self):
        raise RuntimeError("Clearing production Firestore data is not supported.")

