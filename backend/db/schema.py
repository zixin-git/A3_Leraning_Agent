from db import mysql_db


def ensure_extended_tables() -> None:
    statements = [
        """
        CREATE TABLE IF NOT EXISTS learning_event (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            user_id BIGINT UNSIGNED NOT NULL,
            event_type VARCHAR(64) NOT NULL,
            knowledge_point VARCHAR(255),
            detail JSON,
            create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            KEY idx_learning_event_user_id (user_id),
            KEY idx_learning_event_type (event_type)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS quiz_result (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            user_id BIGINT UNSIGNED NOT NULL,
            question TEXT NOT NULL,
            answer TEXT,
            reference_answer TEXT,
            score INT NOT NULL DEFAULT 0,
            feedback TEXT,
            knowledge_point VARCHAR(255),
            create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            KEY idx_quiz_result_user_id (user_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS mastery_record (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            user_id BIGINT UNSIGNED NOT NULL,
            knowledge_point VARCHAR(255) NOT NULL,
            mastery_score INT NOT NULL DEFAULT 0,
            weak_reason TEXT,
            update_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            UNIQUE KEY uk_mastery_user_point (user_id, knowledge_point)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS resource_feedback (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            user_id BIGINT UNSIGNED NOT NULL,
            resource_id BIGINT UNSIGNED,
            rating INT NOT NULL DEFAULT 0,
            comment TEXT,
            create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            KEY idx_resource_feedback_user_id (user_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS generation_batch (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            trace_id VARCHAR(80) NOT NULL,
            user_id BIGINT UNSIGNED NOT NULL,
            profile_snapshot JSON,
            plan JSON,
            status VARCHAR(32) NOT NULL DEFAULT 'running',
            error_summary TEXT,
            start_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            finish_time DATETIME NULL,
            PRIMARY KEY (id),
            UNIQUE KEY uk_generation_batch_trace_id (trace_id),
            KEY idx_generation_batch_user_id (user_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS agent_execution (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            batch_id BIGINT UNSIGNED NOT NULL,
            agent_name VARCHAR(80) NOT NULL,
            status VARCHAR(32) NOT NULL,
            message TEXT,
            score INT,
            retry_count INT NOT NULL DEFAULT 0,
            duration_ms INT NOT NULL DEFAULT 0,
            create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            KEY idx_agent_execution_batch_id (batch_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS resource_source (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            resource_id BIGINT UNSIGNED NOT NULL,
            source_name VARCHAR(255) NOT NULL,
            chunk_index INT,
            relevance_score DOUBLE,
            retrieval_mode VARCHAR(32),
            PRIMARY KEY (id),
            KEY idx_resource_source_resource_id (resource_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
    ]
    for statement in statements:
        mysql_db.execute(statement)

    study_resource_columns = {
        row["Field"] for row in mysql_db.query_all("SHOW COLUMNS FROM study_resource")
    }
    study_resource_extra_columns = {
        "batch_id": "BIGINT UNSIGNED NULL",
        "agent_name": "VARCHAR(80) NULL",
        "knowledge_points": "JSON NULL",
        "personalization": "TEXT NULL",
        "quality_score": "INT NULL",
        "audit_status": "VARCHAR(32) NULL",
        "metadata": "JSON NULL",
    }
    for column, definition in study_resource_extra_columns.items():
        if column not in study_resource_columns:
            mysql_db.execute(f"ALTER TABLE study_resource ADD COLUMN `{column}` {definition}")

    profile_columns = {
        row["Field"] for row in mysql_db.query_all("SHOW COLUMNS FROM student_profile")
    }
    profile_extra_columns = {
        "major": "VARCHAR(120) NULL",
        "target_course": "VARCHAR(120) NULL",
        "challenge_scene": "TEXT NULL",
        "preferred_resource": "TEXT NULL",
        "profile_summary": "TEXT NULL",
    }
    for column, definition in profile_extra_columns.items():
        if column not in profile_columns:
            mysql_db.execute(f"ALTER TABLE student_profile ADD COLUMN `{column}` {definition}")
