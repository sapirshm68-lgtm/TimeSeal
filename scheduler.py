import threading
import time
from datetime import datetime, timezone

class Scheduler(threading.Thread):
    def __init__(self, db):
        super().__init__(daemon=True)
        self.db = db

    def run(self):
        while True:
            with self.db.lock:
                cur = self.db.conn.cursor()
                cur.execute("SELECT id, recipients, open_date FROM capsules WHERE status='pending'")
                rows = cur.fetchall()

                for cid, recipients_json, open_date in rows:
                    open_dt = datetime.fromisoformat(open_date.replace("Z","+00:00"))
                    now = datetime.utcnow().replace(tzinfo=timezone.utc)
                    if now >= open_dt:
                        cur.execute("UPDATE capsules SET status='opened' WHERE id=?", (cid,))
                        recipients = json.loads(recipients_json)
                        for r in recipients:
                            cur.execute("""
                                INSERT INTO notifications (username, message, created_at)
                                VALUES (?, ?, ?)
                            """, (
                                r,
                                f"Capsule {cid} is now open!",
                                datetime.utcnow().isoformat()+"Z"
                            ))
                self.db.conn.commit()
            time.sleep(5)
