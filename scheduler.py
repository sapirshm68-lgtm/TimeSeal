# scheduler.py
import threading # Creates a thread
import time # Makes the loop pause between checks
import json # Used to decode the list of recipients
from datetime import datetime # Time calculations

class Scheduler(threading.Thread):
    """
        Manages the timing of opening capsules.
        Runs in the background and checks if it is time to open pending capsules in the system.
    """
    def __init__(self, db):
        """
            The function initializes the background scheduler thread.
            Receives: db (DatabaseManager) - The database connection object.
            Returns: None.
        """
        # The thread runs only while the server is running
        super().__init__(daemon=True)
        self.db = db

    def run(self):
        """
            The function runs continuously while the server is active, checking for capsules that need to be opened.
            Receives: None.
            Returns: None.
        """
        while True:
            with self.db.lock:
                cur = self.db.conn.cursor()
                # Fetch all capsules that have not been opened yet
                cur.execute("SELECT id, recipients, open_date FROM capsules WHERE status='pending'")
                rows = cur.fetchall()
                now = datetime.now()
                for cid, recipients_json, open_date in rows:
                    try:
                        # Convert the opening date from text to a datetime object
                        open_dt = datetime.fromisoformat(open_date)
                        # Check if the opening time has arrived or passed
                        if now >= open_dt:
                            # Update the status so the capsule is not processed again
                            cur.execute("UPDATE capsules SET status='opened' WHERE id=?", (cid,))
                            # Send a notification to each of the capsule's recipients
                            recipients = json.loads(recipients_json)
                            for r in recipients:
                                cur.execute(
                                    "INSERT INTO notifications (username, message, created_at) VALUES (?, ?, ?)",
                                    (r, f"Capsule #{cid} Unlocked!", datetime.utcnow().isoformat()))

                            # Print to the server console
                            print(f"[!] Capsule {cid} unlocked.")
                    except:
                        # If the date is corrupted, ignore it to prevent the program from crashing
                        pass
                    # Save the changes to the database at the end of the cycle
                self.db.conn.commit()
                # Check every 5 seconds
            time.sleep(5)
