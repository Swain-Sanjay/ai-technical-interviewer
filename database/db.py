from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent.parent
DB_DIR = BASE_DIR / "database"
DB_PATH = DB_DIR / "interviewer.db"


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection with rows accessible by column name."""
    DB_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def _now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


def _column_exists(connection: sqlite3.Connection, table_name: str, column_name: str) -> bool:
    rows = connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    return any(row["name"] == column_name for row in rows)


def _ensure_column(connection: sqlite3.Connection, table_name: str, column_name: str, definition: str) -> None:
    if not _column_exists(connection, table_name, column_name):
        connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def init_db() -> None:
    """Create database tables and apply lightweight schema upgrades."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS interviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                topic TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                average_score REAL,
                strengths TEXT,
                weaknesses TEXT,
                final_verdict TEXT,
                created_at TEXT NOT NULL,
                total_questions INTEGER NOT NULL DEFAULT 5,
                current_question_number INTEGER,
                current_question TEXT,
                status TEXT NOT NULL DEFAULT 'in_progress',
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interview_id INTEGER NOT NULL,
                question_number INTEGER NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                score REAL NOT NULL,
                feedback TEXT NOT NULL,
                improvement TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (interview_id) REFERENCES interviews (id)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )

        _ensure_column(connection, "interviews", "total_questions", "INTEGER NOT NULL DEFAULT 5")
        _ensure_column(connection, "interviews", "current_question_number", "INTEGER")
        _ensure_column(connection, "interviews", "current_question", "TEXT")
        _ensure_column(connection, "interviews", "status", "TEXT NOT NULL DEFAULT 'in_progress'")
        connection.commit()


def create_user_record(username: str, email: str, password_hash: str, salt: str) -> int:
    """Insert a new user and return the created row id."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO users (username, email, password_hash, salt, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (username, email, password_hash, salt, _now()),
        )
        connection.commit()
        return int(cursor.lastrowid)


def get_user_by_username_or_email(username_or_email: str) -> dict[str, Any] | None:
    """Fetch a user using either the username or email."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, username, email, password_hash, salt, created_at
            FROM users
            WHERE username = ? OR email = ?
            """,
            (username_or_email, username_or_email),
        )
        row = cursor.fetchone()
        return dict(row) if row else None


def get_user_by_session_token(token: str) -> dict[str, Any] | None:
    """Fetch a user using a persisted session token."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT u.id, u.username, u.email, u.created_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        )
        row = cursor.fetchone()
        return dict(row) if row else None


def create_session_record(user_id: int, token: str) -> int:
    """Persist a session token and return its row id."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO sessions (user_id, token, created_at)
            VALUES (?, ?, ?)
            """,
            (user_id, token, _now()),
        )
        connection.commit()
        return int(cursor.lastrowid)


def delete_session_record(token: str) -> None:
    """Delete a stored session token."""
    with get_connection() as connection:
        connection.execute("DELETE FROM sessions WHERE token = ?", (token,))
        connection.commit()


def user_exists(username: str, email: str) -> tuple[bool, str]:
    """Check whether a username or email is already taken."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT 1 FROM users WHERE username = ?", (username,))
        if cursor.fetchone():
            return True, "Username already exists."

        cursor.execute("SELECT 1 FROM users WHERE email = ?", (email,))
        if cursor.fetchone():
            return True, "Email already exists."

    return False, ""


def create_interview(user_id: int, topic: str, difficulty: str, total_questions: int = 5) -> int:
    """Create a new interview record and return its id."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO interviews (
                user_id,
                topic,
                difficulty,
                created_at,
                total_questions,
                current_question_number,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, topic, difficulty, _now(), total_questions, 1, "in_progress"),
        )
        connection.commit()
        return int(cursor.lastrowid)


def set_current_question(interview_id: int, question_number: int, question: str) -> None:
    """Update the current interview question state."""
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE interviews
            SET current_question_number = ?, current_question = ?
            WHERE id = ?
            """,
            (question_number, question, interview_id),
        )
        connection.commit()


def get_interview_by_user(interview_id: int, user_id: int) -> dict[str, Any] | None:
    """Fetch an interview only if it belongs to the given user."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                id,
                user_id,
                topic,
                difficulty,
                average_score,
                strengths,
                weaknesses,
                final_verdict,
                created_at,
                total_questions,
                current_question_number,
                current_question,
                status
            FROM interviews
            WHERE id = ? AND user_id = ?
            """,
            (interview_id, user_id),
        )
        row = cursor.fetchone()
        return dict(row) if row else None


def get_active_interview(user_id: int) -> dict[str, Any] | None:
    """Return the latest in-progress interview for a user, if one exists."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                id,
                user_id,
                topic,
                difficulty,
                total_questions,
                current_question_number,
                current_question,
                status,
                created_at
            FROM interviews
            WHERE user_id = ? AND status = 'in_progress'
            ORDER BY datetime(created_at) DESC
            LIMIT 1
            """,
            (user_id,),
        )
        row = cursor.fetchone()
        return dict(row) if row else None


def save_response(
    interview_id: int,
    question_number: int,
    question: str,
    answer: str,
    score: float,
    feedback: str,
    improvement: str,
) -> int:
    """Persist a single interview response and its evaluation."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO responses (
                interview_id,
                question_number,
                question,
                answer,
                score,
                feedback,
                improvement,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                interview_id,
                question_number,
                question,
                answer,
                score,
                feedback,
                improvement,
                _now(),
            ),
        )
        connection.commit()
        return int(cursor.lastrowid)


def finalize_interview(
    interview_id: int,
    average_score: float,
    strengths: str,
    weaknesses: str,
    final_verdict: str,
) -> None:
    """Store the final summary for an interview and mark it complete."""
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE interviews
            SET
                average_score = ?,
                strengths = ?,
                weaknesses = ?,
                final_verdict = ?,
                status = 'completed',
                current_question = NULL
            WHERE id = ?
            """,
            (average_score, strengths, weaknesses, final_verdict, interview_id),
        )
        connection.commit()


def cancel_interview(interview_id: int) -> None:
    """Cancel an in-progress interview so the user can start over."""
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE interviews
            SET
                status = 'cancelled',
                current_question = NULL
            WHERE id = ?
            """,
            (interview_id,),
        )
        connection.commit()


def get_user_history(user_id: int) -> list[dict[str, Any]]:
    """Return prior interviews for a specific user."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                i.id,
                i.topic,
                i.difficulty,
                i.average_score,
                i.strengths,
                i.weaknesses,
                i.final_verdict,
                i.created_at,
                i.status,
                (
                    SELECT COUNT(*)
                    FROM responses r
                    WHERE r.interview_id = i.id
                ) AS response_count
            FROM interviews i
            WHERE i.user_id = ?
            ORDER BY datetime(i.created_at) DESC
            """,
            (user_id,),
        )
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def get_interview_responses(interview_id: int) -> list[dict[str, Any]]:
    """Fetch all responses for a specific interview."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                question_number,
                question,
                answer,
                score,
                feedback,
                improvement,
                created_at
            FROM responses
            WHERE interview_id = ?
            ORDER BY question_number ASC
            """,
            (interview_id,),
        )
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
