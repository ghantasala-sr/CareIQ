from __future__ import annotations

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


SCHEMA = [
    ("query_id", "STRING", "REQUIRED"),
    ("timestamp", "TIMESTAMP", "REQUIRED"),
    ("user_id", "STRING", "REQUIRED"),
    ("user_role", "STRING", "REQUIRED"),
    ("query_text", "STRING", "REQUIRED"),
    ("mode", "STRING", "REQUIRED"),
    ("patient_id", "STRING", "NULLABLE"),
    ("namespaces_queried", "STRING", "REPEATED"),
    ("chunks_retrieved", "INTEGER", "REQUIRED"),
    ("patient_context_used", "BOOLEAN", "REQUIRED"),
    ("confidence_tier", "STRING", "REQUIRED"),
    ("phi_detected_in_query", "BOOLEAN", "REQUIRED"),
    ("phi_types_found", "STRING", "REPEATED"),
    ("tools_called", "STRING", "REPEATED"),
    ("response_time_ms", "INTEGER", "REQUIRED"),
    ("session_id", "STRING", "REQUIRED"),
]


def setup_table() -> dict:
    project_id = os.getenv("GCP_PROJECT_ID", "demo-project")
    dataset_id = os.getenv("BIGQUERY_DATASET", "careiq_audit")
    table_id = os.getenv("BIGQUERY_TABLE", "query_audit_log")
    try:
        from google.cloud import bigquery

        client = bigquery.Client(project=project_id)
        dataset_ref = bigquery.Dataset(f"{project_id}.{dataset_id}")
        dataset_ref.location = os.getenv("GCP_REGION", "us-central1")
        client.create_dataset(dataset_ref, exists_ok=True)

        schema = [
            bigquery.SchemaField(name, field_type, mode=mode)
            for name, field_type, mode in SCHEMA
        ]
        table_ref = bigquery.Table(f"{project_id}.{dataset_id}.{table_id}", schema=schema)
        client.create_table(table_ref, exists_ok=True)
        return {
            "project_id": project_id,
            "dataset": dataset_id,
            "table": table_id,
            "schema_fields": len(SCHEMA),
            "status": "ready",
        }
    except Exception as exc:
        return {
            "project_id": project_id,
            "dataset": dataset_id,
            "table": table_id,
            "schema_fields": len(SCHEMA),
            "status": "not_configured",
            "reason": str(exc),
        }


def table_path() -> dict:
    return {
        "project_id": os.getenv("GCP_PROJECT_ID", "demo-project"),
        "dataset": os.getenv("BIGQUERY_DATASET", "careiq_audit"),
        "table": os.getenv("BIGQUERY_TABLE", "query_audit_log"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", action="store_true")
    args = parser.parse_args()
    print(setup_table())
