# models.py
from encryption_manager import EncryptionManager
from datetime import datetime, timezone
import json

# =========================
# User
# =========================
class User:
    def __init__(self, username):
        self.username = username
        self.priv_key = None
        self.pub_path = None
        self.priv_path = None

    def ensure_keys(self):
        self.priv_path, self.pub_path = EncryptionManager.ensure_keys_exist(self.username)

    def load_private(self):
        self.priv_key = EncryptionManager.load_private(self.username)
        return self.priv_key


# =========================
# BaseCapsule   מחלקת בסיס
# =========================
class BaseCapsule:
    """
    מחלקת בסיס שמייצגת קפסולה באופן כללי
    (מי שלח ומתי מותר לפתוח)
    """

    def __init__(self, sender, open_date):
        self.sender = sender          # מי יצר את הקפסולה
        self.open_date = open_date    # מתי מותר לפתוח (UTC)

    def is_openable(self):
        """
        בדיקה כללית: האם הגענו לזמן הפתיחה
        """
        now = datetime.now(timezone.utc)
        open_dt = datetime.fromisoformat(self.open_date.replace("Z", "+00:00"))
        return now >= open_dt


# =========================
# Capsule   יורשת מ־BaseCapsule
# =========================
class Capsule(BaseCapsule):
    """
    קפסולה אמיתית בפרויקט:
    יורשת את ההתנהגות הבסיסית
    ומוסיפה תוכן, נמענים וסטטוס
    """

    def __init__(self, sender, recipients, open_date, envelopes, status="pending"):
        # ירושה: קוראים לבנאי של מחלקת הבסיס
        super().__init__(sender, open_date)

        self.recipients = recipients      # רשימת נמענים
        self.envelopes = envelopes        # תוכן מוצפן לכל נמען
        self.status = status              # pending / opened

    def mark_opened(self):
        """
        שינוי סטטוס הקפסולה לפתוחה
        """
        self.status = "opened"

    def is_recipient(self, username):
        """
        בדיקה האם משתמש הוא נמען
        """
        return username in self.recipients
