from sqlalchemy import inspect, text


def ensure_schema_columns(db):
    """Add any newly introduced columns on existing tables without dropping user data."""
    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())
    dialect = db.engine.dialect.name
    is_mysql = dialect == "mysql"
    is_postgres = dialect == "postgresql"
    preparer = db.engine.dialect.identifier_preparer

    long_text = "LONGTEXT" if is_mysql else "TEXT"
    datetime_type = "TIMESTAMP" if is_postgres else "DATETIME"
    bool_default_false = "BOOLEAN DEFAULT FALSE" if is_postgres else "BOOLEAN DEFAULT 0"

    migrations = {
        "user": {
            "google_id": "VARCHAR(128)",
            "auth_provider": "VARCHAR(20) NOT NULL DEFAULT 'email'",
            "avatar_url": "VARCHAR(500)",
        },
        "user_profile": {
            "theme": "VARCHAR(20) DEFAULT 'dark'",
            "theme_accent": "VARCHAR(30) DEFAULT 'indigo'",
            "daily_study_goal_mins": "INTEGER DEFAULT 120",
            "focus_mins": "INTEGER DEFAULT 25",
            "short_break_mins": "INTEGER DEFAULT 5",
            "long_break_mins": "INTEGER DEFAULT 15",
            "long_break_interval": "INTEGER DEFAULT 4",
        },
        "task": {
            "subject_id": "INTEGER",
            "task_type": "VARCHAR(20) DEFAULT 'study'",
            "priority": "VARCHAR(10) DEFAULT 'Medium'",
            "scheduled_date": "DATE",
            "start_time": "VARCHAR(10)",
            "end_time": "VARCHAR(10)",
            "reminder_at": datetime_type,
            "notes": "TEXT",
        },
        "note": {
            "subject_id": "INTEGER",
            "is_pinned": bool_default_false,
            "ai_summary": long_text,
            "ai_explanation": long_text,
            "key_points": long_text,
            "revision_points": long_text,
            "flashcards_json": long_text,
            "created_at": datetime_type,
        },
        "focus_session": {
            "subject_id": "INTEGER",
            "task_id": "INTEGER",
            "session_type": "VARCHAR(20) DEFAULT 'focus'",
            "note": "VARCHAR(240)",
        },
        "resource": {
            "subject_id": "INTEGER",
            "file_name": "VARCHAR(255)",
            "stored_path": "VARCHAR(500)",
            "mime_type": "VARCHAR(120)",
            "file_size": "INTEGER DEFAULT 0",
            "ai_summary": long_text,
            "created_at": datetime_type,
        },
    }

    with db.engine.begin() as conn:
        for table, columns in migrations.items():
            if table not in existing_tables:
                continue
            current_cols = {c["name"] for c in inspector.get_columns(table)}
            quoted_table = preparer.quote(table)
            for col_name, col_def in columns.items():
                if col_name not in current_cols:
                    quoted_col = preparer.quote(col_name)
                    conn.execute(text(f"ALTER TABLE {quoted_table} ADD COLUMN {quoted_col} {col_def}"))
        if is_mysql and "user" in existing_tables:
            # Allow NULL password_hash for Google-only accounts on upgraded MySQL DBs
            cols = {c["name"]: c for c in inspector.get_columns("user")}
            if "password_hash" in cols and not cols["password_hash"].get("nullable", True):
                conn.execute(text("ALTER TABLE `user` MODIFY COLUMN `password_hash` VARCHAR(255) NULL"))
