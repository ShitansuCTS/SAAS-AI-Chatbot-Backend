# chat_history = {}


# def get_chat_history(session_id: str):
#     return chat_history.get(session_id, [])


# def save_chat_message(session_id: str, question: str, answer: str):

#     if session_id not in chat_history:
#         chat_history[session_id] = []

#     chat_history[session_id].append({
#         "question": question,
#         "answer": answer
#     })


from app.memory.database import get_db_connection


def initialize_chat_table():
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chat_history (
                    id BIGSERIAL PRIMARY KEY,
                    session_id VARCHAR(255) NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                );
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_history_session
                ON chat_history (session_id, id);
            """)


def get_chat_history(session_id: str):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT question, answer
                FROM chat_history
                WHERE session_id = %s
                ORDER BY id ASC;
            """, (session_id,))

            rows = cursor.fetchall()

    return [
        {"question": row[0], "answer": row[1]}
        for row in rows
    ]


def list_chat_sessions(limit: int = 50, offset: int = 0):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                WITH ranked_messages AS (
                    SELECT
                        session_id,
                        question,
                        answer,
                        created_at,
                        id,
                        COUNT(*) OVER (
                            PARTITION BY session_id
                        ) AS message_count,
                        FIRST_VALUE(question) OVER (
                            PARTITION BY session_id
                            ORDER BY id ASC
                        ) AS title,
                        ROW_NUMBER() OVER (
                            PARTITION BY session_id
                            ORDER BY id DESC
                        ) AS latest_message
                    FROM chat_history
                )
                SELECT
                    session_id,
                    title,
                    question AS last_question,
                    answer AS last_answer,
                    message_count,
                    created_at AS last_message_at
                FROM ranked_messages
                WHERE latest_message = 1
                ORDER BY last_message_at DESC, session_id
                LIMIT %s OFFSET %s;
            """, (limit, offset))

            rows = cursor.fetchall()

    return [
        {
            "session_id": row[0],
            "title": row[1],
            "last_question": row[2],
            "last_answer": row[3],
            "message_count": row[4],
            "last_message_at": row[5],
        }
        for row in rows
    ]


def get_chat_session_messages(session_id: str):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, question, answer, created_at
                FROM chat_history
                WHERE session_id = %s
                ORDER BY id ASC;
            """, (session_id,))

            rows = cursor.fetchall()

    return [
        {
            "id": row[0],
            "question": row[1],
            "answer": row[2],
            "created_at": row[3],
        }
        for row in rows
    ]


def save_chat_message(session_id: str, question: str, answer: str):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO chat_history (session_id, question, answer)
                VALUES (%s, %s, %s);
            """, (session_id, question, answer))
                

def initialize_leads_table():
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS leads (
                   id BIGSERIAL PRIMARY KEY,
                   session_id VARCHAR(255) NOT NULL,
                   name VARCHAR(255) NOT NULL,
                   email VARCHAR(255),
                   phone VARCHAR(50),
                   status VARCHAR(50) NOT NULL DEFAULT 'new',
                   consent BOOLEAN NOT NULL DEFAULT FALSE,
                   created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
               );
       """)
            cursor.execute("""
               ALTER TABLE leads
               ADD COLUMN IF NOT EXISTS visitor_id VARCHAR(255);
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS lead_capture_state (
                    session_id VARCHAR(255) PRIMARY KEY,
                    status VARCHAR(50) NOT NULL DEFAULT 'not_shown',
                    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                );
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_leads_session
                ON leads (session_id);
            """)
            cursor.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_leads_visitor_id_unique
                ON leads (visitor_id)
                WHERE visitor_id IS NOT NULL;
            """)
            

def save_lead(
    session_id: str,
    name: str,
    email: str = None,
    phone: str = None,
    consent: bool = False,
    visitor_id: str | None = None,
):
    if not consent:
        raise ValueError("Customer consent is required to save a lead.")

    if not name or not name.strip():
        raise ValueError("Customer name is required.")

    if not email and not phone:
        raise ValueError("Email address or phone number is required.")

    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            if visitor_id is not None:
                cursor.execute("""
                    INSERT INTO leads (
                        session_id, visitor_id, name, email, phone, consent
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (visitor_id)
                    WHERE visitor_id IS NOT NULL
                    DO UPDATE SET
                        session_id = EXCLUDED.session_id,
                        name = EXCLUDED.name,
                        email = EXCLUDED.email,
                        phone = EXCLUDED.phone,
                        consent = EXCLUDED.consent
                    RETURNING id;
                """, (
                    session_id,
                    visitor_id,
                    name,
                    email,
                    phone,
                    consent,
                ))
                return cursor.fetchone()[0]

            cursor.execute("""
                SELECT id
                FROM leads
                WHERE session_id = %s
                ORDER BY id DESC
                LIMIT 1;
            """, (session_id,))

            existing_lead = cursor.fetchone()

            if existing_lead:
                cursor.execute("""
                    UPDATE leads
                    SET name = %s,
                        email = %s,
                        phone = %s,
                        consent = %s
                    WHERE id = %s
                    RETURNING id;
                """, (
                    name,
                    email,
                    phone,
                    consent,
                    existing_lead[0]
                ))

            else:
                cursor.execute("""
                    INSERT INTO leads (
                        session_id,
                        name,
                        email,
                        phone,
                        consent
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id;
                """, (
                    session_id,
                    name,
                    email,
                    phone,
                    consent
                ))

            lead_id = cursor.fetchone()[0]

    return lead_id

def has_submitted_lead(
    session_id: str | None = None,
    *,
    visitor_id: str | None = None,
) -> bool:
    if visitor_id is None and session_id is None:
        raise ValueError("A visitor ID or session ID is required.")

    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            if visitor_id is not None:
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM leads
                        WHERE visitor_id = %s
                        AND consent = TRUE
                    );
                """, (visitor_id,))
            else:
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM leads
                        WHERE session_id = %s
                        AND consent = TRUE
                    );
                """, (session_id,))

            return cursor.fetchone()[0]

def list_leads(limit: int = 50, offset: int = 0):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT name, email, phone, session_id, consent, status, created_at
                FROM leads
                ORDER BY created_at DESC, id DESC
                LIMIT %s OFFSET %s;
            """, (limit, offset))

            rows = cursor.fetchall()

    return [
        {
            "name": row[0],
            "email": row[1],
            "phone": row[2],
            "session_id": row[3],
            "consent": row[4],
            "status": row[5],
            "created_at": row[6],
        }
        for row in rows
    ]


def get_lead_capture_status(session_id: str):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT status
                FROM lead_capture_state
                WHERE session_id = %s;
            """, (session_id,))

            result = cursor.fetchone()

    return result[0] if result else "not_shown"


def mark_lead_form_shown(session_id: str):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO lead_capture_state (session_id, status)
                VALUES (%s, 'shown')
                ON CONFLICT (session_id)
                DO UPDATE SET
                    status = 'shown',
                    updated_at = CURRENT_TIMESTAMP;
            """, (session_id,))        