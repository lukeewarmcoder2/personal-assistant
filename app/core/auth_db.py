# app/core/auth_db.py
# SQLite database for User Authentication and Session Management

import sqlite3
import hashlib
import secrets
import time
from pathlib import Path
import logging

from app.core.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

DB_PATH = PROJECT_ROOT / "data" / "users.db"

def init_db():
    """Initialize the SQLite database for users and sessions."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        
        # Create users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
        ''')
        
        # Create sessions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                FOREIGN KEY (username) REFERENCES users (username)
            )
        ''')
        conn.commit()
    logger.info("Authentication Database initialized.")

def _hash_password(password: str, salt: bytes) -> str:
    """Hash password securely using PBKDF2."""
    key = hashlib.pbkdf2_hmac(
        'sha256', 
        password.encode('utf-8'), 
        salt, 
        100000
    )
    return key.hex()

def register_user(username: str, password: str) -> bool:
    """Register a new user to the database."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT username FROM users WHERE username = ?", (username,))
        if cursor.fetchone() is not None:
            return False  # User already exists
            
        salt = secrets.token_bytes(16)
        pwd_hash = _hash_password(password, salt)
        now = int(time.time())
        
        cursor.execute(
            "INSERT INTO users (username, password_hash, salt, created_at) VALUES (?, ?, ?, ?)",
            (username, pwd_hash, salt.hex(), now)
        )
        conn.commit()
        return True

def verify_credentials(username: str, password: str) -> bool:
    """Verify a user's password against the database."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT password_hash, salt FROM users WHERE username = ?", (username,))
        row = cursor.fetchone()
        
        if row is None:
            return False  # User not found
            
        stored_hash, salt_hex = row
        salt = bytes.fromhex(salt_hex)
        check_hash = _hash_password(password, salt)
        
        return stored_hash == check_hash

def create_session(username: str) -> str:
    """Create a new session token for the user, valid for 7 days."""
    token = secrets.token_hex(32)
    expires_at = int(time.time()) + (7 * 24 * 60 * 60) # 7 days
    
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO sessions (token, username, expires_at) VALUES (?, ?, ?)",
            (token, username, expires_at)
        )
        conn.commit()
    return token

def get_session_user(token: str) -> str | None:
    """Validate a session token and return the username."""
    now = int(time.time())
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT username FROM sessions WHERE token = ? AND expires_at > ?", (token, now))
        row = cursor.fetchone()
        if row:
            return row[0]
    return None

# Initialize the db when module loads
init_db()
