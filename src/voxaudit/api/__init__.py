"""FastAPI ingest & verdict aggregator API and local SQLite/Postgres storage layer."""

from voxaudit.api.storage import AuditStorage

__all__ = ["AuditStorage"]
