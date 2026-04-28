# database_manager.py
import sqlite3  # Local database management library
import threading # Thread management for parallel execution
from datetime import datetime # Date and time handling

class DatabaseManager:
    """
        Manages the system's database. Creates tables, saves users, manages capsules, and handles secure database communication.
    """
    def __init__(self, db_file="timeseal_v2.db"):
        """
            The function initializes the database connection and creates the necessary tables.
            Receives: db_file (str) - The name of the database file.
            Returns: None.
        """
        self.db_file = db_file
        self.conn = sqlite3.connect(self.db_file, check_same_thread=False)
        self.lock = threading.Lock()
        self.init_tables()

    def init_tables(self):
        """
            The function creates the necessary database tables if they do not already exist.
            Receives: None.
            Returns: None.
        """
        with self.lock: # Lock ensures only one thread accesses the DB at a time
            cur = self.conn.cursor()
            # users table
            # Stores personal details, password hash, and public key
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
            # Stores encrypted envelopes, open dates, and status
            cur.execute("""
                        CREATE TABLE IF NOT EXISTS capsules (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            sender TEXT,
                            recipients TEXT,
                            open_date TEXT,
                            envelope_json TEXT,
                            status TEXT DEFAULT 'pending',
                            created_at TEXT,
                            mood TEXT
                        )
                        """)
            # notifications table
            # Stores system messages for users
            cur.execute("""
                        CREATE TABLE IF NOT EXISTS notifications (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            username TEXT,
                            message TEXT,
                            created_at TEXT
                        )
                        """)
            self.conn.commit()

    # Server helper functions
    def add_user(self, username, pwd_hash, pub_key, full_name="", email=""):
        """
            The function adds a new user to the system.
            Receives: username (str), pwd_hash (str), pub_key (str), full_name (str), email (str).
            Returns: bool - True if registration succeeds, False if the user already exists.
        """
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
        """
            The function fetches the user's password hash for authentication.
            Receives: username (str) - The name of the user.
            Returns: str or None - The password hash if found, otherwise None.
        """
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT password_hash FROM users WHERE username=?", (username,))
            row = cur.fetchone()
            return row[0] if row else None

    def get_public_key(self, username):
        """
            The function fetches the user's public key to encrypt a capsule for them.
            Receives: username (str) - The name of the recipient.
            Returns: str or None - The public key in PEM format if found, otherwise None.
        """
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT public_key_pem FROM users WHERE username=?", (username,))
            row = cur.fetchone()
            return row[0] if row else None