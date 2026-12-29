"""Persist original and reviewed receipt snapshots in PostgreSQL."""

import os
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


class ReceiptStore:
    def __init__(self, dsn):
        self.dsn = dsn

    @classmethod
    def configured(cls):
        dsn = os.getenv("VIETRECEIPT_DATABASE_URL")
        if dsn or (os.getenv("PGHOST") and os.getenv("PGDATABASE")):
            return cls(dsn or "")
        return None

    def connect(self):
        return psycopg.connect(self.dsn, connect_timeout=5, row_factory=dict_row)

    def initialize(self):
        with self.connect() as db:
            db.execute("SELECT pg_advisory_xact_lock(29371, 1)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS receipts (
                    id uuid PRIMARY KEY,
                    revision integer NOT NULL DEFAULT 1,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now(),
                    current_result jsonb NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS receipt_revisions (
                    receipt_id uuid NOT NULL REFERENCES receipts(id),
                    revision integer NOT NULL,
                    recorded_at timestamptz NOT NULL DEFAULT now(),
                    result jsonb NOT NULL,
                    PRIMARY KEY (receipt_id, revision)
                )
            """)
            db.execute("""
                CREATE INDEX IF NOT EXISTS receipts_updated_idx ON receipts (updated_at DESC, id DESC)
            """)

    def insert(self, result):
        receipt_id = uuid4()
        with self.connect() as db:
            row = db.execute("""
                INSERT INTO receipts (id, current_result) VALUES (%s, %s)
                RETURNING id, revision, created_at, updated_at
            """, (receipt_id, Jsonb(result))).fetchone()
            db.execute("""
                INSERT INTO receipt_revisions (receipt_id, revision, result) VALUES (%s, 1, %s)
            """, (receipt_id, Jsonb(result)))
        return row

    def list(self, limit, offset):
        with self.connect() as db:
            return db.execute("""
                SELECT id, revision, created_at, updated_at,
                       current_result->>'image_name' AS image_name,
                       current_result->>'status' AS status,
                       current_result->>'footer_status' AS footer_status,
                       current_result#>>'{header,seller_name}' AS seller_name,
                       current_result#>>'{header,seller_tax_id}' AS seller_tax_id,
                       current_result#>>'{header,date}' AS invoice_date,
                       current_result#>'{footer,total_amount}' AS total_amount,
                       current_result#>>'{footer,currency}' AS currency
                FROM receipts ORDER BY updated_at DESC, id DESC LIMIT %s OFFSET %s
            """, (limit, offset)).fetchall()

    def accounting_rows(self):
        with self.connect() as db, db.cursor(name="accounting_rows") as cursor:
            cursor.execute("""
                SELECT id, revision, current_result->>'image_name' AS image_name,
                       current_result#>>'{header,receipt_id}' AS invoice_number,
                       current_result#>>'{header,date}' AS invoice_date,
                       current_result#>>'{header,seller_name}' AS seller_name,
                       current_result#>>'{header,seller_tax_id}' AS seller_tax_id,
                       current_result#>>'{footer,currency}' AS currency,
                       current_result#>'{footer,subtotal}' AS subtotal,
                       current_result#>'{footer,pre_tax_amount}' AS pre_tax_amount,
                       current_result#>'{footer,tax_rate}' AS tax_rate,
                       current_result#>'{footer,vat}' AS vat,
                       current_result#>'{footer,discount}' AS discount,
                       current_result#>'{footer,total_amount}' AS total_amount,
                       current_result#>>'{footer,payment_method}' AS payment_method
                FROM receipts ORDER BY updated_at DESC, id
            """)
            yield from cursor

    def get(self, receipt_id, revision=None):
        with self.connect() as db:
            if revision is None:
                return db.execute("""
                    SELECT id, revision, created_at, updated_at, current_result AS receipt
                    FROM receipts WHERE id = %s
                """, (receipt_id,)).fetchone()
            return db.execute("""
                SELECT receipt_id AS id, revision, recorded_at AS updated_at, result AS receipt
                FROM receipt_revisions WHERE receipt_id = %s AND revision = %s
            """, (receipt_id, revision)).fetchone()

    def update(self, receipt_id, expected, edit):
        with self.connect() as db:
            previous = db.execute("""
                SELECT revision, current_result FROM receipts WHERE id = %s FOR UPDATE
            """, (receipt_id,)).fetchone()
            if previous is None:
                return None
            if previous["revision"] != expected:
                raise StaleRevision(previous["revision"])
            result = edit(previous["current_result"])
            row = db.execute("""
                UPDATE receipts SET revision = revision + 1, updated_at = now(), current_result = %s
                WHERE id = %s
                RETURNING id, revision, created_at, updated_at, current_result AS receipt
            """, (Jsonb(result), receipt_id)).fetchone()
            db.execute("""
                INSERT INTO receipt_revisions (receipt_id, revision, result) VALUES (%s, %s, %s)
            """, (receipt_id, row["revision"], Jsonb(result)))
        return row


class StaleRevision(Exception):
    def __init__(self, revision):
        self.revision = revision
