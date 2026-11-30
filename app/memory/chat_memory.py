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


import os
import psycopg
from dotenv import load_dotenv

load_dotenv()


def get_db_connection():
    database_url = os.getenv("DATABASE_URL")

    if database_url:
        return psycopg.connect(database_url)

    return psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )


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
            

def save_lead(
    session_id: str,
    name: str,
    email: str = None,
    phone: str = None,
    consent: bool = False
):
    if not consent:
        raise ValueError("Customer consent is required to save a lead.")

    if not name or not name.strip():
        raise ValueError("Customer name is required.")

    if not email and not phone:
        raise ValueError("Email address or phone number is required.")

    with get_db_connection() as connection:
        with connection.cursor() as cursor:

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