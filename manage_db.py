#manage_db.py
import sqlite3
import hashlib

DB_FILE = "timeseal.db"

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def fix_users():
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()

    # 1️⃣ הוספת השדה password_hash אם הוא לא קיים
    cur.execute("PRAGMA table_info(users)")
    columns = [col[1] for col in cur.fetchall()]
    if "password_hash" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
        print("Added column 'password_hash' to users table")

    # 2️⃣ עדכון כל המשתמשים הישנים עם סיסמא זמנית
    cur.execute("SELECT username FROM users WHERE password_hash IS NULL OR password_hash=''")
    users = [u[0] for u in cur.fetchall()]
    for username in users:
        cur.execute("UPDATE users SET password_hash=? WHERE username=?",
                    (hash_password("changeme"), username))
        print(f"Updated user '{username}' with temporary password 'changeme'")

    conn.commit()
    conn.close()
    print("Database fix complete. All old users now have a password.")

if __name__ == "__main__":
    fix_users()
