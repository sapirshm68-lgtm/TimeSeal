# server.py
import socket
import threading
import struct
import json
import hashlib
import time
from datetime import datetime, timezone
from database_manager import DatabaseManager

HOST = "0.0.0.0"
PORT = 9009
db = DatabaseManager()

# HELPER FUNCTIONS
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def send_json(sock, obj):
    try:
        data = json.dumps(obj).encode()
        sock.sendall(struct.pack("!I", len(data)))
        sock.sendall(data)
    except Exception as e:
        print(f"Error sending data: {e}")

def recv_json(sock):
    try:
        header = sock.recv(4)
        if not header: return None
        ln = struct.unpack("!I", header)[0]
        data = b""
        while len(data) < ln:
            chunk = sock.recv(ln - len(data))
            if not chunk: return None
            data += chunk
        return json.loads(data.decode())
    except:
        return None

# LOGIC HANDLERS
def action_register(payload):
    username = payload.get("username")
    password = payload.get("password")
    pubkey = payload.get("public_key_pem")

    full_name = payload.get("full_name", "")
    email = payload.get("email", "")

    if not username or not pubkey or not password:
        return {"status": "error", "error": "missing fields"}

    password_hash = hash_password(password)
    success = db.add_user(username, password_hash, pubkey, full_name, email)

    if success:
        return {"status": "ok"}
    else:
        return {"status": "error", "error": "username exists"}

def action_login(payload):
    username = payload.get("username")
    password = payload.get("password")
    stored_hash = db.get_user_hash(username)

    if not stored_hash:
        return {"status": "error", "error": "User not found"}

    if hash_password(password) != stored_hash:
        return {"status": "error", "error": "Wrong password"}

    return {"status": "ok"}

def action_get_public_key(payload):
    username = payload.get("username")
    pem = db.get_public_key(username)
    if pem:
        return {"status": "ok", "public_key_pem": pem}
    return {"status": "error", "error": "User not found"}

def action_send_capsule(payload):
    sender = payload.get("sender")
    recipients = payload.get("recipients")
    open_date = payload.get("open_date")
    envelopes = payload.get("envelopes")

    if not (sender and recipients and open_date and envelopes):
        return {"status": "error", "error": "missing fields"}

    with db.lock:
        cur = db.conn.cursor()
        cur.execute("""
            INSERT INTO capsules (sender, recipients, open_date, envelope_json, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (sender, json.dumps(recipients), open_date, json.dumps(envelopes), datetime.utcnow().isoformat() + "Z"))

        for r in recipients:
            cur.execute("INSERT INTO notifications (username, message, created_at) VALUES (?, ?, ?)",
                        (r, f"New TimeSeal from {sender}!", datetime.utcnow().isoformat() + "Z"))
        db.conn.commit()

    return {"status": "ok"}


def action_list_capsules(payload):
    username = payload.get("username")
    result = []
    with db.lock:
        cur = db.conn.cursor()
        cur.execute("SELECT id, sender, open_date, status, recipients FROM capsules")
        rows = cur.fetchall()
        for cid, sender, open_date, status, recipients_json in rows:
            recipients = json.loads(recipients_json)
            if username in recipients:
                result.append({
                    "id": cid,
                    "sender": sender,
                    "open_date": open_date,
                    "status": status
                })
    return {"status": "ok", "capsules": result}


def action_fetch_capsule(payload):
    username = payload.get("username")
    capsule_id = payload.get("capsule_id")

    with db.lock:
        cur = db.conn.cursor()
        if capsule_id:
            cur.execute("SELECT envelope_json, open_date, status FROM capsules WHERE id=?", (capsule_id,))
        else:
            open_date_req = payload.get("open_time")
            cur.execute("SELECT envelope_json, open_date, status FROM capsules WHERE open_date=?", (open_date_req,))

        row = cur.fetchone()

    if not row:
        return {"status": "error", "error": "not found"}

    envelope_json, open_date, status = row
    envelopes = json.loads(envelope_json)

    now = datetime.now(timezone.utc)
    try:
        open_dt = datetime.fromisoformat(open_date.replace("Z", "+00:00"))
    except:
        return {"status": "error", "error": "Date Error"}

    if now < open_dt:
        return {"status": "error", "error": "LOCKED: Not yet open!", "open_date": open_date}

    if status != "opened" and capsule_id:
        with db.lock:
            cur = db.conn.cursor()
            cur.execute("UPDATE capsules SET status='opened' WHERE id=?", (capsule_id,))
            db.conn.commit()

    if username in envelopes:
        return {"status": "ok", "envelope": envelopes[username], "open_date": open_date}
    else:
        return {"status": "error", "error": "You are not a recipient"}

def action_list_notifications(payload):
    username = payload.get("username")
    out = []
    with db.lock:
        cur = db.conn.cursor()
        cur.execute("SELECT message, created_at FROM notifications WHERE username=? ORDER BY id DESC LIMIT 10",
                    (username,))
        rows = cur.fetchall()
        for msg, created_at in rows:
            out.append({"message": msg, "created_at": created_at})
    return {"status": "ok", "notifications": out}


def action_get_user_stats(payload):
    target_username = payload.get("username")

    if not target_username:
        return {"status": "error", "error": "User not specified"}

    with db.lock:
        cur = db.conn.cursor()
        try:
            cur.execute("SELECT created_at FROM users WHERE username=?", (target_username,))
            row = cur.fetchone()
            if not row:
                return {"status": "error", "error": "User not found"}
            join_date = row[0] if row[0] else datetime.now().strftime("%Y-%m-%d")
        except Exception as e:
            join_date = "Unknown"

        cur.execute("SELECT recipients FROM capsules WHERE sender=?", (target_username,))
        rows = cur.fetchall()

        sent_count = len(rows)
        unique_friends = set()

        for (recipients_json,) in rows:
            try:
                recips = json.loads(recipients_json)
                for r in recips:
                    unique_friends.add(r)
            except:
                pass

    return {
        "status": "ok",
        "stats": {
            "joined": join_date,
            "sent_count": sent_count,
            "friends_count": len(unique_friends)
        }
    }


# MAIN LOOP
ACTIONS = {
    "register": action_register,
    "login": action_login,
    "get_public_key": action_get_public_key,
    "send_capsule": action_send_capsule,
    "list_capsules": action_list_capsules,
    "fetch_capsule": action_fetch_capsule,
    "list_notifications": action_list_notifications,
    "get_user_stats": action_get_user_stats
}


def handle_client(conn, addr):
    try:
        while True:
            msg = recv_json(conn)
            if not msg: break

            action = msg.get("action")
            payload = msg.get("payload", {})

            handler = ACTIONS.get(action)
            if handler:
                resp = handler(payload)
                send_json(conn, resp)
            else:
                send_json(conn, {"status": "error", "error": "unknown action"})
    except Exception as e:
        print(f"[-] Error with {addr}: {e}")
    finally:
        conn.close()


def scheduler_loop():
    while True:
        with db.lock:
            cur = db.conn.cursor()
            cur.execute("SELECT id, recipients, open_date FROM capsules WHERE status='pending'")
            rows = cur.fetchall()

            now = datetime.utcnow().replace(tzinfo=timezone.utc)

            for cid, recipients_json, open_date in rows:
                try:
                    open_dt = datetime.fromisoformat(open_date.replace("Z", "+00:00"))
                    if now >= open_dt:
                        cur.execute("UPDATE capsules SET status='opened' WHERE id=?", (cid,))
                        recipients = json.loads(recipients_json)
                        for r in recipients:
                            cur.execute("INSERT INTO notifications (username, message, created_at) VALUES (?, ?, ?)",
                                        (r, f"Capsule #{cid} Unlocked!", datetime.utcnow().isoformat() + "Z"))
                        print(f"[!] Capsule {cid} unlocked.")
                except:
                    pass
            db.conn.commit()
        time.sleep(10)


if __name__ == "__main__":
    t = threading.Thread(target=scheduler_loop, daemon=True)
    t.start()

    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((HOST, PORT))
    s.listen(5)
    print(f"[*] Server listening on {HOST}:{PORT}")

    while True:
        conn, addr = s.accept()
        threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()