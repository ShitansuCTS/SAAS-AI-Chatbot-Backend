from uuid import UUID, uuid4

from app.memory.database import get_db_connection


class KnowledgeSourceBusyError(Exception):
    """Raised when an ingestion and deletion operation conflict."""


def initialize_knowledge_sources_table():
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_sources (
                    id UUID PRIMARY KEY,
                    source_key TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    source_type VARCHAR(30) NOT NULL,
                    status VARCHAR(20) NOT NULL
                        CHECK (status IN (
                            'processing', 'ready', 'failed', 'deleting'
                        )),
                    chunks_stored INTEGER NOT NULL DEFAULT 0
                        CHECK (chunks_stored >= 0),
                    pages_crawled INTEGER NOT NULL DEFAULT 0
                        CHECK (pages_crawled >= 0),
                    pages_failed INTEGER NOT NULL DEFAULT 0
                        CHECK (pages_failed >= 0),
                    error_message TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_knowledge_sources_created_at
                ON knowledge_sources (created_at DESC);
            """)

            cursor.execute("""
                ALTER TABLE knowledge_sources
                ADD COLUMN IF NOT EXISTS pages_crawled INTEGER NOT NULL DEFAULT 0;
            """)

            cursor.execute("""
                ALTER TABLE knowledge_sources
                ADD COLUMN IF NOT EXISTS pages_failed INTEGER NOT NULL DEFAULT 0;
            """)

            cursor.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM pg_constraint
                        WHERE conrelid = 'knowledge_sources'::regclass
                          AND contype = 'c'
                          AND pg_get_constraintdef(oid) ILIKE '%deleting%'
                    ) THEN
                        ALTER TABLE knowledge_sources
                        DROP CONSTRAINT IF EXISTS knowledge_sources_status_check;

                        ALTER TABLE knowledge_sources
                        ADD CONSTRAINT knowledge_sources_status_check
                        CHECK (status IN (
                            'processing', 'ready', 'failed', 'deleting'
                        ));
                    END IF;
                END;
                $$;
            """)


def _source_record(row):
    return {
        "id": row[0],
        "name": row[1],
        "source_type": row[2],
        "status": row[3],
        "chunks_stored": row[4],
        "pages_crawled": row[5],
        "pages_failed": row[6],
        "error_message": row[7],
        "created_at": row[8],
        "updated_at": row[9],
    }


def begin_source_ingestion(name: str, source_type: str, source_key: str):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO knowledge_sources (
                    id, source_key, name, source_type, status
                )
                VALUES (%s, %s, %s, %s, 'processing')
                ON CONFLICT (source_key)
                DO UPDATE SET
                    name = EXCLUDED.name,
                    source_type = EXCLUDED.source_type,
                    status = 'processing',
                    error_message = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE knowledge_sources.status != 'deleting'
                RETURNING
                    id, name, source_type, status, chunks_stored,
                    pages_crawled, pages_failed, error_message,
                    created_at, updated_at;
            """, (uuid4(), source_key, name, source_type))

            row = cursor.fetchone()
            if row is None:
                raise KnowledgeSourceBusyError(
                    "This source is being deleted. Try again after deletion completes."
                )

            return _source_record(row)


def begin_source_deletion(source_id: UUID):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE knowledge_sources
                SET status = 'deleting',
                    error_message = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s AND status != 'processing'
                RETURNING
                    id, name, source_type, status, chunks_stored,
                    pages_crawled, pages_failed, error_message,
                    created_at, updated_at;
            """, (source_id,))

            row = cursor.fetchone()
            if row is not None:
                return _source_record(row)

            cursor.execute(
                "SELECT status FROM knowledge_sources WHERE id = %s;",
                (source_id,),
            )
            existing = cursor.fetchone()
            if existing is None:
                return None

            raise KnowledgeSourceBusyError(
                "This source is still processing. Try deleting it again when processing finishes."
            )


def mark_source_deletion_failed(source_id: UUID, error_message: str):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE knowledge_sources
                SET error_message = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s AND status = 'deleting';
            """, (error_message, source_id))


def delete_knowledge_source_record(source_id: UUID) -> bool:
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                DELETE FROM knowledge_sources
                WHERE id = %s AND status = 'deleting'
                RETURNING id;
            """, (source_id,))

            return cursor.fetchone() is not None


def mark_source_ready(
    source_id: UUID,
    chunks_stored: int,
    pages_crawled: int = 0,
    pages_failed: int = 0,
):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE knowledge_sources
                SET status = 'ready',
                    chunks_stored = %s,
                    pages_crawled = %s,
                    pages_failed = %s,
                    error_message = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
                RETURNING
                    id, name, source_type, status, chunks_stored,
                    pages_crawled, pages_failed, error_message,
                    created_at, updated_at;
            """, (chunks_stored, pages_crawled, pages_failed, source_id))

            row = cursor.fetchone()
            if row is None:
                raise LookupError(f"Knowledge source {source_id} was not found.")

            return _source_record(row)


def mark_source_failed(
    source_id: UUID,
    error_message: str,
    chunks_stored: int | None = None,
    pages_crawled: int | None = None,
    pages_failed: int | None = None,
):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE knowledge_sources
                SET status = 'failed',
                    chunks_stored = COALESCE(%s, chunks_stored),
                    pages_crawled = COALESCE(%s, pages_crawled),
                    pages_failed = COALESCE(%s, pages_failed),
                    error_message = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
                RETURNING
                    id, name, source_type, status, chunks_stored,
                    pages_crawled, pages_failed, error_message,
                    created_at, updated_at;
            """, (
                chunks_stored,
                pages_crawled,
                pages_failed,
                error_message,
                source_id,
            ))

            row = cursor.fetchone()
            if row is None:
                raise LookupError(f"Knowledge source {source_id} was not found.")

            return _source_record(row)


def list_knowledge_sources():
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    id, name, source_type, status, chunks_stored,
                    pages_crawled, pages_failed, error_message,
                    created_at, updated_at
                FROM knowledge_sources
                ORDER BY created_at DESC, id DESC;
            """)

            return [_source_record(row) for row in cursor.fetchall()]
