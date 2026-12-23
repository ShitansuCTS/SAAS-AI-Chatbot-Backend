import json

from app.memory.database import get_db_connection


DEFAULT_COMPANY_CONFIGURATION = {
    "company_name": "Tech tide",
    "logo_url": None,
    "agent_name": "Nova",
    "system_prompt": "",
    "fallback_message": (
        "I'm sorry, I couldn't find that information in our verified sources."
    ),
    "support_email": "sales@crushaderstech.com",
    "support_phone": "+91 9124613014 / +91 9124613012",
    "widget": {
        "primary_color": "#2563EB",
        "position": "right",
        "header_title": "Nova",
        "welcome_message": "Hi there! \U0001F44B Welcome! How can I help you today?",
        "starter_questions": ["What services do you offer?", "How can I contact your team?"],
        "input_placeholder": "Type your message...",
        "show_disclaimer": True,
        "show_powered_by": True,
    },
}


def initialize_company_configuration_table():
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS company_configuration (
                    id SMALLINT PRIMARY KEY CHECK (id = 1),
                    settings JSONB NOT NULL DEFAULT '{}'::jsonb,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)
            cursor.execute("""
                ALTER TABLE company_configuration
                ADD COLUMN IF NOT EXISTS settings JSONB NOT NULL
                    DEFAULT '{}'::jsonb;
            """)
            cursor.execute("""
                DO $$
                BEGIN
                    IF EXISTS (
                        SELECT 1
                        FROM information_schema.columns
                        WHERE table_schema = current_schema()
                          AND table_name = 'company_configuration'
                          AND column_name = 'company_name'
                    ) THEN
                        EXECUTE '
                            UPDATE company_configuration
                            SET settings = jsonb_set(
                                settings,
                                ''{company_name}'',
                                to_jsonb(company_name),
                                true
                            )
                            WHERE NOT (settings ? ''company_name'')
                        ';
                        ALTER TABLE company_configuration
                        DROP COLUMN company_name;
                    END IF;
                END
                $$;
            """)
            cursor.execute("""
                INSERT INTO company_configuration (id, settings)
                VALUES (1, %s::jsonb)
                ON CONFLICT (id) DO NOTHING;
            """, (json.dumps(DEFAULT_COMPANY_CONFIGURATION),))
            cursor.execute("""
                UPDATE company_configuration
                SET settings =
                    %s::jsonb
                    || settings
                    || jsonb_build_object(
                        'widget',
                        %s::jsonb->'widget'
                        || COALESCE(settings->'widget', '{}'::jsonb)
                    );
            """, (
                json.dumps(DEFAULT_COMPANY_CONFIGURATION),
                json.dumps(DEFAULT_COMPANY_CONFIGURATION),
            ))


def get_company_configuration():
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT settings, updated_at
                FROM company_configuration
                WHERE id = 1;
            """)
            row = cursor.fetchone()

    if row is None:
        raise LookupError("Company configuration has not been initialized.")

    settings = row[0]
    if not isinstance(settings, dict):
        raise TypeError("Company configuration settings must be a JSON object.")

    company_name = settings.get("company_name")
    if not isinstance(company_name, str) or not company_name.strip():
        raise ValueError("The configured company name is missing or invalid.")

    return {
        "settings": settings,
        "updated_at": row[1],
    }


def get_company_name() -> str:
    return get_company_configuration()["settings"]["company_name"]


def update_company_configuration(settings: dict):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE company_configuration
                SET settings =
                    settings
                    || (%s::jsonb - 'widget')
                    || jsonb_build_object(
                        'widget',
                        COALESCE(settings->'widget', '{}'::jsonb)
                        || COALESCE(%s::jsonb->'widget', '{}'::jsonb)
                    ),
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = 1
                RETURNING settings, updated_at;
            """, (json.dumps(settings), json.dumps(settings)))
            row = cursor.fetchone()

    if row is None:
        raise LookupError("Company configuration has not been initialized.")

    return {"settings": row[0], "updated_at": row[1]}
