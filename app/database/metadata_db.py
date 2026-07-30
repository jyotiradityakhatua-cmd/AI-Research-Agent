import sqlite3
import json
import hashlib
from datetime import datetime
from typing import List, Dict, Any, Optional
from app.config import settings

class MetadataDB:
    def __init__(self, db_path=None):
        self.db_path = str(db_path or settings.DATABASE_PATH)
        self._init_db()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _hash_password(self, password: str) -> str:
        return hashlib.sha256(password.encode('utf-8')).hexdigest()

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Reports table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary TEXT,
                    markdown_path TEXT,
                    pdf_path TEXT,
                    sources_json TEXT,
                    chunk_count INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Uploaded Documents table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    chunk_count INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Execution Logs
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS execution_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    task_type TEXT NOT NULL,
                    query TEXT NOT NULL,
                    status TEXT NOT NULL,
                    details_json TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Insert default user 101 if not present
            cursor.execute("SELECT * FROM users WHERE username = ?", ("user_101",))
            if not cursor.fetchone():
                default_pw = self._hash_password("password123")
                cursor.execute(
                    "INSERT INTO users (id, username, email, password_hash) VALUES (?, ?, ?, ?)",
                    ("user_101", "user_101", "user101@research.ai", default_pw)
                )
            conn.commit()

    def register_user(self, username: str, email: str, password: str) -> Dict[str, Any]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            user_id = f"user_{username.lower().strip().replace(' ', '_')}"
            pw_hash = self._hash_password(password)

            # Check if user already exists
            cursor.execute("SELECT * FROM users WHERE username = ? OR email = ?", (username, email))
            existing = cursor.fetchone()
            if existing:
                raise ValueError("User with this username or email already exists")

            cursor.execute(
                "INSERT INTO users (id, username, email, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, username, email, pw_hash, datetime.utcnow().isoformat())
            )
            conn.commit()
            return {
                "id": user_id,
                "username": username,
                "email": email,
                "created_at": datetime.utcnow().isoformat()
            }

    def authenticate_user(self, username_or_email: str, password: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            pw_hash = self._hash_password(password)
            cursor.execute(
                "SELECT * FROM users WHERE (username = ? OR email = ?) AND password_hash = ?",
                (username_or_email, username_or_email, pw_hash)
            )
            row = cursor.fetchone()
            if row:
                return {
                    "id": row["id"],
                    "username": row["username"],
                    "email": row["email"],
                    "created_at": row["created_at"]
                }
            return None

    def save_report(
        self,
        report_id: str,
        user_id: str,
        topic: str,
        title: str,
        summary: str,
        markdown_path: str,
        pdf_path: str,
        sources: List[Dict[str, Any]],
        chunk_count: int = 0
    ):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO reports 
                (id, user_id, topic, title, summary, markdown_path, pdf_path, sources_json, chunk_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report_id,
                    user_id,
                    topic,
                    title,
                    summary,
                    markdown_path,
                    pdf_path,
                    json.dumps(sources),
                    chunk_count,
                    datetime.utcnow().isoformat()
                )
            )
            conn.commit()

    def save_document(
        self,
        doc_id: str,
        user_id: str,
        filename: str,
        file_path: str,
        file_type: str,
        chunk_count: int = 0
    ):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO documents
                (id, user_id, filename, file_path, file_type, chunk_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (doc_id, user_id, filename, file_path, file_type, chunk_count, datetime.utcnow().isoformat())
            )
            conn.commit()

    def get_reports(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if user_id:
                cursor.execute("SELECT * FROM reports WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
            else:
                cursor.execute("SELECT * FROM reports ORDER BY created_at DESC")
            
            rows = cursor.fetchall()
            reports = []
            for r in rows:
                item = dict(r)
                if item.get("sources_json"):
                    try:
                        item["sources"] = json.loads(item["sources_json"])
                    except Exception:
                        item["sources"] = []
                reports.append(item)
            return reports

    def get_report_by_id(self, report_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM reports WHERE id = ?", (report_id,))
            row = cursor.fetchone()
            if row:
                item = dict(row)
                if item.get("sources_json"):
                    try:
                        item["sources"] = json.loads(item["sources_json"])
                    except Exception:
                        item["sources"] = []
                return item
            return None

    def get_documents(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if user_id:
                cursor.execute("SELECT * FROM documents WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
            else:
                cursor.execute("SELECT * FROM documents ORDER BY created_at DESC")
            return [dict(r) for r in cursor.fetchall()]

    def log_execution(self, user_id: str, task_type: str, query: str, status: str, details: Optional[Dict[str, Any]] = None):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO execution_logs (user_id, task_type, query, status, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, task_type, query, status, json.dumps(details or {}), datetime.utcnow().isoformat())
            )
            conn.commit()

metadata_db = MetadataDB()
