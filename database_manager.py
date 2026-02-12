# database_manager.py
import sqlite3
import threading
from datetime import datetime

class DatabaseManager:
    def __init__(self, db_file="timeseal_v2.db"):
        self.db_file = db_file
        # check_same_thread=False
        self.conn = sqlite3.connect(self.db_file, check_same_thread=False)
        self.lock = threading.Lock()
        self.init_tables()

    def init_tables(self):
        with self.lock:
            cur = self.conn.cursor()
            # users table
            cur.execute("""
                        CREATE TABLE IF NOT EXISTS users (
                            username TEXT PRIMARY KEY,
                            password_hash TEXT,
                            public_key_pem TEXT,
                            full_name TEXT,
                            email TEXT,
                            created_at TEXT  
                        )
                        """)
            # capsules table
            cur.execute("""
                        CREATE TABLE IF NOT EXISTS capsules (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            sender TEXT,
                            recipients TEXT,
                            open_date TEXT,
                            envelope_json TEXT,
                            status TEXT DEFAULT 'pending',
                            created_at TEXT
                        )
                        """)
            # notifications table
            cur.execute("""
                        CREATE TABLE IF NOT EXISTS notifications (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            username TEXT,
                            message TEXT,
                            created_at TEXT
                        )
                        """)
            self.conn.commit()

    # --- פונקציות עזר לשרת ---
    def add_user(self, username, pwd_hash, pub_key, full_name="", email=""):
        with self.lock:
            created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            cur = self.conn.cursor()
            try:
                cur.execute("""
                    INSERT INTO users (username, password_hash, public_key_pem, full_name, email, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (username, pwd_hash, pub_key, full_name, email, created_at))

                self.conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    def get_user_hash(self, username):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT password_hash FROM users WHERE username=?", (username,))
            row = cur.fetchone()
            return row[0] if row else None

    def get_public_key(self, username):
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT public_key_pem FROM users WHERE username=?", (username,))
            row = cur.fetchone()
            return row[0] if row else None