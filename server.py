# server.py
import socket # Network communication
import threading # Managing threads to execute multiple operations in parallel
import struct # Packing data into binary format
import json # Converts text to Python objects and vice versa
import hashlib # Password hashing
from datetime import datetime # Time management
from database_manager import DatabaseManager # Database handling
from scheduler import Scheduler # Background process that checks times

# Listening on all interfaces
HOST = "0.0.0.0"
PORT = 9009
db = DatabaseManager()

# HELPER FUNCTIONS

def hash_password(password: str) -> str:
    """
        The function encrypts a password using SHA-256 hashing.
        Receives: password (str) - The plaintext password.
        Returns: str - The hashed password.
    """""
    return hashlib.sha256(password.encode()).hexdigest()

def send_json(sock, obj):
    """
        The function sends a JSON object over a socket connection by first sending its size.
        Receives: sock (socket) - The client connection, obj (dict) - The data object to send.
        Returns: None.
    """""
    try:
        data = json.dumps(obj).encode()
        sock.sendall(struct.pack("!I", len(data)))
        sock.sendall(data)
    except Exception as e:
        print(f"Error sending data: {e}")

def recv_json(sock):
    """
        The function receives a JSON message from a socket connection by first reading its size.
        Receives: sock (socket) - The client connection.
        Returns: dict or None - The decoded JSON object, or None if the connection drops.
    """""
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
    """
        The function handles new user registration, hashes the password, and saves it to the database.
        Receives: payload (dict) - The registration data (username, password, public_key_pem, etc.).
        Returns: dict - A status dictionary indicating success ("ok") or failure ("error").
    """""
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
    """
        The function verifies user credentials by comparing the hashed passwords.
        Receives: payload (dict) - The login data containing the username and password.
        Returns: dict - A status dictionary indicating success ("ok") or failure ("error").
    """""
    username = payload.get("username")
    password = payload.get("password")
    stored_hash = db.get_user_hash(username)
    if not stored_hash:
        return {"status": "error", "error": "User not found"}
    if hash_password(password) != stored_hash:
        return {"status": "error", "error": "Wrong password"}
    return {"status": "ok"}

def action_get_public_key(payload):
    """
        The function fetches a user's public key so others can encrypt capsules for them.
        Receives: payload (dict) - The request data containing the target username.
        Returns: dict - A dictionary containing the public key or an error message.
    """""
    username = payload.get("username")
    pem = db.get_public_key(username)
    if pem:
        return {"status": "ok", "public_key_pem": pem}
    return {"status": "error", "error": "User not found"}

def action_send_capsule(payload):
    """
        The function saves a new encrypted capsule and sends notifications to the recipients.
        Receives: payload (dict) - The capsule data (sender, recipients, open_date, envelopes, mood).
        Returns: dict - A status dictionary indicating success ("ok") or failure ("error").
    """
    sender = payload.get("sender")
    recipients = payload.get("recipients")
    open_date = payload.get("open_date")
    envelopes = payload.get("envelopes")
    mood = payload.get("mood", "⏳")

    if not (sender and recipients and open_date and envelopes):
        return {"status": "error", "error": "missing fields"}
    with db.lock:
        cur = db.conn.cursor()
        cur.execute("""
            INSERT INTO capsules (sender, recipients, open_date, envelope_json, created_at, mood)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (sender, json.dumps(recipients), open_date, json.dumps(envelopes), datetime.utcnow().isoformat(), mood))
        for r in recipients:
            cur.execute("INSERT INTO notifications (username, message, created_at) VALUES (?, ?, ?)",
                        (r, f"New TimeSeal from {sender}!", datetime.utcnow().isoformat()))
        db.conn.commit()
    return {"status": "ok"}

def action_list_capsules (payload) :
    """
        The function returns a list of capsules addressed to the requesting user.
        Receives: payload (dict) - The request data containing the username.
        Returns: dict - A dictionary containing a list of capsule metadata.
        Decisionmaking: Only returns metadata (sender, open_date, mood, status)
        and not the encrypted content itself, saving network bandwidth until
        the user actually requests to open a specific capsule.
    """
    username = payload.get("username")
    result = []
    with db.lock:
        cur = db.conn.cursor()
        cur.execute("SELECT id, sender, open_date, status, recipients, mood FROM capsules")
        rows = cur.fetchall()
        for cid, sender, open_date, status, recipients_json, mood in rows:
            recipients = json.loads(recipients_json)
            if username in recipients:
                result.append({
                    "id": cid,
                    "sender": sender,
                    "open_date": open_date,
                    "status": status,
                    "mood": mood
                })
    return {"status": "ok", "capsules": result}

def action_fetch_capsule(payload):
    """
        The function opens and returns the capsule content if its opening date has arrived.
        Receives: payload (dict) - The request data containing the username and capsule_id.
        Returns: dict - The encrypted envelope if it is time to open, or an error message.
    """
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
    now = datetime.now()
    try:
        open_dt = datetime.fromisoformat(open_date)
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
    """
        The function retrieves the last 10 notifications for the user.
        Receives: payload (dict) - The request data containing the username.
        Returns: dict - A dictionary containing the list of recent notifications.
    """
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
    """
        The function calculates the statistical data displayed on the user's profile card.
        Receives: payload (dict) - The request data containing the username.
        Returns: dict - A dictionary containing the join date, sent capsules count, and unique friends count.
    """
    target_username = payload.get("username")
    if not target_username:
        return {"status": "error", "error": "User not specified"}
    with db.lock:
        cur = db.conn.cursor()
        # Fetching the join date
        try:
            cur.execute("SELECT created_at FROM users WHERE username=?", (target_username,))
            row = cur.fetchone()
            if not row:
                return {"status": "error", "error": "User not found"}
            join_date = row[0] if row[0] else datetime.now().strftime("%Y-%m-%d")
        except Exception as e:
            join_date = "Unknown"
        # Counting the capsules sent by the user
        cur.execute("SELECT recipients FROM capsules WHERE sender=?", (target_username,))
        sent_rows = cur.fetchall()
        sent_count = len(sent_rows)
        cur.execute("SELECT sender, recipients FROM capsules")
        all_capsules = cur.fetchall()
        unique_friends = set()
        for sender, recipients_json in all_capsules:
            try:
                recips = json.loads(recipients_json)
                # If I am the sender - add all recipients who are not me
                if sender == target_username:
                    for r in recips:
                        if r != target_username:
                            unique_friends.add(r)
                # If I am a recipient - add the sender (if they are not me)
                elif target_username in recips:
                    if sender != target_username:
                        unique_friends.add(sender)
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

# Dictionary linking action names to their specific handler functions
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
    """
        The function reads requests and handles a client connection in a separate thread.
        Receives: conn (socket) - The client socket connection, addr (tuple) - The client's IP address and port.
        Returns: None.
    """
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


if __name__ == "__main__":
    t = Scheduler(db)
    t.start()
    # Server setup and listening to clients
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((HOST, PORT))
    s.listen(5)
    print(f"[*] Server listening on {HOST}:{PORT}")
    # Parallel work with each client
    while True:
        conn, addr = s.accept()
        threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()