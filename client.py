import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkcalendar import DateEntry
import socket, struct, json, os, base64, random
from datetime import datetime, timedelta
from encryption_manager import EncryptionManager

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 9009
ASSETS_DIR = "assets"

# colors
COLORS = {
    "bg": "#fff7ec",  # Cream
    "panel": "#ffffff",  # White
    "sidebar": "#f5cbd7",  # Blush
    "accent": "#442f2a",  # Grey Brown
    "accent_hover": "#070d0d",
    "text": "#442f2a",
    "text_dark": "#070d0d",
    "success": "#81c784",
    "error": "#e57373",
    "highlight": "#fff7ec",

    "login_bg": "#442f2a",
    "login_fg": "#fff7ec",
    "login_btn": "#f5cbd7",
    "login_btn_text": "#442f2a"
}

# fonts
FONT_MAIN = ("Calibri", 12)
FONT_BOLD = ("Calibri", 12, "bold")
FONT_TITLE = ("Calibri", 26, "bold")


# NETWORKING
def send_json(sock, obj):
    data = json.dumps(obj).encode()
    sock.sendall(struct.pack("!I", len(data)))
    sock.sendall(data)


def recv_json(sock):
    header = sock.recv(4)
    if not header: raise ConnectionError()
    ln = struct.unpack("!I", header)[0]
    data = b""
    while len(data) < ln:
        chunk = sock.recv(ln - len(data))
        if not chunk: raise ConnectionError()
        data += chunk
    return json.loads(data.decode())


def server_call(action, payload):
    try:
        s = socket.socket()
        s.settimeout(3)
        s.connect((SERVER_HOST, SERVER_PORT))
        send_json(s, {"action": action, "payload": payload})
        resp = recv_json(s)
        s.close()
        return resp
    except Exception as e:
        return {"status": "error", "error": "Server unavailable"}


# --- GUI CLASS
class TimeSealGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("TimeSeal ✨")
        self.root.geometry("950x650")
        self.root.configure(bg=COLORS["bg"])

        self.username = None
        self.setup_styles()

        self.main_container = tk.Frame(root, bg=COLORS["bg"])
        self.main_container.pack(fill="both", expand=True)

        self.show_login()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')

        style.configure("TFrame", background=COLORS["bg"])
        style.configure("Panel.TFrame", background=COLORS["panel"])
        style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=FONT_MAIN)
        style.configure("Panel.TLabel", background=COLORS["panel"], foreground=COLORS["text"], font=FONT_MAIN)
        style.configure("Header.TLabel", font=FONT_TITLE, foreground=COLORS["accent_hover"], background=COLORS["panel"])
        style.configure("MainHeader.TLabel", font=FONT_TITLE, foreground=COLORS["accent_hover"],
                        background=COLORS["bg"])

        # Button Style
        style.configure("TButton", font=FONT_BOLD, background=COLORS["accent"], foreground="white", borderwidth=0,
                        padding=8)
        style.map("TButton", background=[('active', COLORS["accent_hover"])], foreground=[('active', 'white')])

        # Entry & Treeview
        style.configure("TEntry", fieldbackground="white", foreground=COLORS["text_dark"], bordercolor=COLORS["accent"])
        style.configure("Treeview", background="white", foreground=COLORS["text"], fieldbackground="white",
                        font=("Calibri", 11), rowheight=35)
        style.configure("Treeview.Heading", background=COLORS["sidebar"], foreground=COLORS["text_dark"],
                        font=("Calibri", 11, "bold"))
        style.map("Treeview", background=[('selected', COLORS["highlight"])])

    def clear_frame(self):
        for widget in self.main_container.winfo_children():
            widget.destroy()

    def create_header(self, parent, text, bg_color=COLORS["bg"]):
        lbl = tk.Label(parent, text=text, font=("Segoe UI", 20, "bold"), fg=COLORS["accent_hover"], bg=bg_color)
        lbl.pack(pady=(20, 5))
        line = tk.Frame(parent, height=3, bg=COLORS["highlight"], width=80)
        line.pack(pady=(0, 20))

    # --- SCREENS ---
    def show_login(self):
        self.clear_frame()
        self.main_container.configure(bg=COLORS["login_bg"])

        panel = tk.Frame(self.main_container, bg=COLORS["login_bg"], padx=50, pady=45, bd=1, relief="solid")
        panel.configure(highlightbackground=COLORS["login_fg"], highlightthickness=1, bd=0)
        panel.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(panel, text="TimeSeal ✨", font=("Calibri", 36, "bold"), bg=COLORS["login_bg"],
                 fg=COLORS["login_fg"]).pack(pady=(0, 5))
        tk.Label(panel, text="Keep your memories safe", font=("Calibri", 12, "italic"), bg=COLORS["login_bg"],
                 fg=COLORS["sidebar"]).pack(pady=(0, 30))

        def create_styled_entry(parent, label_text, is_password=False):
            wrapper = tk.Frame(parent, bg=COLORS["login_bg"])
            wrapper.pack(fill="x", pady=8)
            tk.Label(wrapper, text=label_text, font=("Calibri", 11), bg=COLORS["login_bg"], fg=COLORS["login_fg"]).pack(
                anchor="w", padx=2)
            entry = tk.Entry(wrapper, width=42, font=("Calibri", 12), bg=COLORS["bg"], fg=COLORS["text"], bd=0,
                             relief="flat")
            if is_password: entry.config(show="•")
            entry.pack(fill="x", ipady=8, padx=1)
            tk.Frame(wrapper, height=2, bg=COLORS["login_btn"]).pack(fill="x")
            return entry

        self.entry_user = create_styled_entry(panel, "USERNAME 👤")
        self.entry_pass = create_styled_entry(panel, "PASSWORD 🔒", is_password=True)

        btn_login = tk.Button(panel, text="LOGIN", command=self.do_login, width=20, font=("Calibri", 13, "bold"),
                              bg=COLORS["login_btn"], fg=COLORS["text"], bd=0, cursor="hand2", pady=10)
        btn_login.pack(pady=(35, 25), fill="x")

        lbl_reg = tk.Label(panel, text="Create new account", bg=COLORS["login_bg"], fg=COLORS["login_fg"],
                           cursor="hand2", font=("Calibri", 10))
        lbl_reg.pack()
        tk.Frame(panel, bg=COLORS["login_fg"], height=1, width=120).pack(pady=(2, 0))
        lbl_reg.bind("<Button-1>", lambda e: self.show_register())

    def show_register(self):
        self.clear_frame()
        self.main_container.configure(bg=COLORS["login_bg"])

        panel = tk.Frame(self.main_container, bg=COLORS["login_bg"], padx=50, pady=45, bd=1, relief="solid")
        panel.configure(highlightbackground=COLORS["login_fg"], highlightthickness=1, bd=0)
        panel.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(panel, text="Join Us 🌸", font=("Calibri", 36, "bold"), bg=COLORS["login_bg"],
                 fg=COLORS["login_fg"]).pack(pady=(0, 20))

        def create_styled_entry(parent, label_text, is_password=False):
            wrapper = tk.Frame(parent, bg=COLORS["login_bg"])
            wrapper.pack(fill="x", pady=5)
            tk.Label(wrapper, text=label_text, font=("Calibri", 11), bg=COLORS["login_bg"], fg=COLORS["login_fg"]).pack(
                anchor="w", padx=2)
            entry = tk.Entry(wrapper, width=42, font=("Calibri", 12), bg=COLORS["bg"], fg=COLORS["text"], bd=0,
                             relief="flat")
            if is_password: entry.config(show="•")
            entry.pack(fill="x", ipady=8, padx=1)
            tk.Frame(wrapper, height=2, bg=COLORS["login_btn"]).pack(fill="x")
            return entry

        self.reg_entries = {}
        fields_config = [("USERNAME 👤", "username", False), ("PASSWORD 🔒", "password", True),
                         ("FULL NAME 📝", "full_name", False), ("EMAIL 📧", "email", False)]
        for label, key, is_pass in fields_config:
            self.reg_entries[key] = create_styled_entry(panel, label, is_pass)

        def do_reg():
            u, p = self.reg_entries["username"].get(), self.reg_entries["password"].get()
            if not u or not p: return
            try:
                priv, pub_path = EncryptionManager.ensure_keys_exist(u)
                with open(pub_path, "rb") as f:
                    pub_key = f.read().decode()
                resp = server_call("register", {
                    "username": u, "password": p, "public_key_pem": pub_key,
                    "full_name": self.reg_entries["full_name"].get(),
                    "email": self.reg_entries["email"].get()
                })
                if resp["status"] == "ok":
                    messagebox.showinfo("Yay!", "Welcome to the family! 💕")
                    self.show_login()
                else:
                    messagebox.showerror("Error", resp.get("error"))
            except Exception as e:
                messagebox.showerror("Error", f"Registration failed: {e}")

        tk.Button(panel, text="SIGN UP ✨", command=do_reg, width=20, font=("Calibri", 13, "bold"),
                  bg=COLORS["login_btn"], fg=COLORS["text"], bd=0, cursor="hand2", pady=10).pack(pady=(30, 20),
                                                                                                 fill="x")

        lbl_back = tk.Label(panel, text="Back to Login", bg=COLORS["login_bg"], fg=COLORS["login_fg"], cursor="hand2",
                            font=("Calibri", 10))
        lbl_back.pack()
        tk.Frame(panel, bg=COLORS["login_fg"], height=1, width=80).pack(pady=(2, 0))
        lbl_back.bind("<Button-1>", lambda e: self.show_login())

    def do_login(self):
        u = self.entry_user.get()
        p = self.entry_pass.get()
        resp = server_call("login", {"username": u, "password": p})
        if resp["status"] == "ok":
            self.username = u
            try:
                EncryptionManager.ensure_keys_exist(u)
                self.show_dashboard()
            except:
                messagebox.showwarning("Warning", "Login successful, but keys are missing on this PC.")
                self.show_dashboard()
        else:
            messagebox.showerror("Oh no!", resp.get("error"))

    # --- DASHBOARD ---
    def show_dashboard(self):
        self.clear_frame()
        self.main_container.configure(bg=COLORS["bg"])

        sidebar = tk.Frame(self.main_container, bg=COLORS["sidebar"], width=240)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(sidebar, text="TimeSeal", font=("Segoe UI", 26, "bold"), bg=COLORS["sidebar"],
                 fg=COLORS["accent"]).pack(pady=(40, 5))
        tk.Label(sidebar, text=f"Hello, {self.username} 🌸", font=("Segoe UI", 11), bg=COLORS["sidebar"],
                 fg=COLORS["text"]).pack(pady=(0, 30))

        nav_opts = [
            ("💌  My Capsules", self.page_my_capsules),
            ("✨  New Capsule", lambda: self.page_new_capsule()),
            ("👤  My Profile", lambda: self.show_user_profile(self.username)),  # כפתור חדש!
            ("🔔  Notifications", self.page_notifications),
            ("🚪  Logout", lambda: self.show_login())
        ]

        for text, cmd in nav_opts:
            tk.Button(sidebar, text=text, font=("Segoe UI", 12), bg=COLORS["sidebar"], fg=COLORS["text_dark"], bd=0,
                      activebackground=COLORS["highlight"], activeforeground=COLORS["text_dark"],
                      command=cmd, anchor="w", padx=30, pady=10).pack(fill="x", pady=2)

        self.content_area = tk.Frame(self.main_container, bg=COLORS["bg"], padx=30, pady=30)
        self.content_area.pack(side="left", fill="both", expand=True)
        self.page_my_capsules()

    # --- NEW FEATURE: PROFILE CARD 👤 ---
    def show_user_profile(self, target_username):
            resp = server_call("get_user_stats", {"username": target_username})

            if resp["status"] != "ok":
                messagebox.showerror("Error", f"Could not load profile: {resp.get('error')}")
                return

            stats = resp["stats"]

            try:
                date_part = str(stats["joined"]).split()[0]
                dt = datetime.strptime(date_part, "%Y-%m-%d")
                formatted_date = dt.strftime("%b %Y")  # דוגמה: Oct 2023
            except:
                formatted_date = str(stats["joined"])

            profile_win = tk.Toplevel(self.root)
            profile_win.title(f"Profile: {target_username}")
            try:
                x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 175
                y = self.root.winfo_y() + (self.root.winfo_height() // 2) - 225
                profile_win.geometry(f"350x450+{x}+{y}")
            except:
                profile_win.geometry("350x450")

            bg_color = COLORS.get("panel", "#252526")
            fg_color = COLORS.get("text", "#E0E0E0")
            accent_color = COLORS.get("accent", "#BB86FC")

            profile_win.configure(bg=bg_color)
            profile_win.transient(self.root)
            profile_win.grab_set()

            # בחירת אווטאר לפי אותיות השם
            avatars = ["🦊", "🦄", "🦉", "🦋", "🍄", "🐙", "🐞", "🦁", "🐨", "🐝"]
            avatar_char = avatars[sum(ord(c) for c in target_username) % len(avatars)]

            # --- כפתור סגירה ---
            tk.Button(profile_win, text="✕", bg=bg_color, fg=fg_color, bd=0, font=("Arial", 14),
                      command=profile_win.destroy, cursor="hand2").place(x=310, y=10)

            # --- תצוגת אווטאר ושם ---
            tk.Label(profile_win, text=avatar_char, font=("Segoe UI Emoji", 80), bg=bg_color).pack(pady=(40, 10))
            tk.Label(profile_win, text=f"@{target_username}", font=("Calibri", 22, "bold"), bg=bg_color,
                     fg=accent_color).pack()

            # תגית קטנה
            tag_text = "Time Sealer ⏳" if target_username != self.username else "That's You! ⭐"
            tk.Label(profile_win, text=tag_text, font=("Calibri", 10, "bold"), bg=COLORS.get("sidebar", "#1E1E1E"),
                     fg=fg_color, padx=10, pady=2).pack(pady=5)

            tk.Frame(profile_win, height=2, width=200, bg=COLORS.get("bg", "#121212")).pack(pady=15)

            # --- מסגרת סטטיסטיקות ---
            stats_frame = tk.Frame(profile_win, bg=bg_color)
            stats_frame.pack(pady=5)

            def make_stat(parent, val, label):
                f = tk.Frame(parent, bg=bg_color, padx=15)
                f.pack(side="left")
                tk.Label(f, text=str(val), font=("Calibri", 16, "bold"), bg=bg_color, fg=accent_color).pack()
                tk.Label(f, text=label, font=("Calibri", 10), bg=bg_color, fg="#999").pack()

            make_stat(stats_frame, stats["sent_count"], "Sent")
            make_stat(stats_frame, formatted_date, "Joined")
            make_stat(stats_frame, stats["friends_count"]-1, "Friends")

            # --- כפתור שליחת הודעה (אם זה לא אני) ---
            if target_username != self.username:
                tk.Button(profile_win, text=f"SEND CAPSULE 💌",
                          bg=COLORS.get("sidebar", "#1E1E1E"), fg="black", font=("Calibri", 10, "bold"), bd=0, padx=20, pady=10,
                          cursor="hand2",
                          command=lambda: [profile_win.destroy(),
                                           self.page_new_capsule(prefill_recipient=target_username)]).pack(
                    side="bottom", pady=30, fill="x", padx=40)
            else:
                tk.Label(profile_win, text="Keep making memories!", font=("Calibri", 10, "italic"), bg=bg_color,
                         fg="#999").pack(side="bottom", pady=30)


    def page_my_capsules(self):
        for w in self.content_area.winfo_children(): w.destroy()
        self.create_header(self.content_area, "My Collection 💌")

        table_frame = tk.Frame(self.content_area, bg="white", bd=1, relief="solid")
        table_frame.pack(fill="both", expand=True)

        cols = ("ID", "Sender", "Open Date", "Status")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", height=15)  # שמרתי כ-self.tree

        self.tree.column("ID", width=50, anchor="center")
        self.tree.column("Sender", width=150)
        self.tree.column("Open Date", width=200)
        self.tree.column("Status", width=100, anchor="center")

        for c in cols: self.tree.heading(c, text=c)
        self.tree.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")

        resp = server_call("list_capsules", {"username": self.username})
        if resp["status"] == "ok":
            if not resp["capsules"]:
                tk.Label(table_frame, text="No memories yet... 🍃", bg="white", fg="#999").place(relx=0.5, rely=0.5,
                                                                                                anchor="center")
            for c in resp["capsules"]:
                tag = "locked" if c["status"] == "pending" else "unlocked"
                status_display = "🔒 Locked" if c["status"] == "pending" else "🔓 Open"
                self.tree.insert("", "end", values=(c.get("id", "?"), c["sender"], c["open_date"], status_display),
                                 tags=(tag,))

        self.tree.tag_configure("locked", foreground="#9e9e9e")
        self.tree.tag_configure("unlocked", foreground=COLORS["accent_hover"], font=("Segoe UI", 10, "bold"))

        self.tree.bind("<Double-1>", self.try_open_capsule)

        self.tree.bind("<ButtonRelease-1>", self.on_tree_click)

        btn_frame = tk.Frame(self.content_area, bg=COLORS["bg"])
        btn_frame.pack(pady=20)
        ttk.Button(btn_frame, text="OPEN CAPSULE 🗝️", command=self.try_open_capsule).pack()

    def on_tree_click(self, event):
        region = self.tree.identify("region", event.x, event.y)
        if region != "cell": return

        column = self.tree.identify_column(event.x)  # מחזיר '#1', '#2' וכו'
        if column == "#2":  # עמודת Sender
            item_id = self.tree.identify_row(event.y)
            if item_id:
                values = self.tree.item(item_id, "values")
                sender_name = values[1]  # הערך השני הוא השולח
                self.show_user_profile(sender_name)

    def try_open_capsule(self, event=None):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Item", "Please click on a message to open it first! 👆")
            return
        item = self.tree.item(sel[0])
        cid = item["values"][0]
        open_date = item["values"][2]

        resp = server_call("fetch_capsule", {"username": self.username, "capsule_id": cid, "open_time": open_date})
        if resp["status"] == "ok":
            self.decrypt_and_show(resp["envelope"])
            self.page_my_capsules()
        else:
            messagebox.showerror("Not yet! 🕰️", resp.get("error"))

    def decrypt_and_show(self, envelope):
        try:
            priv = EncryptionManager.load_private(self.username)
            plaintext = EncryptionManager.decrypt_envelope(priv, envelope)
            data = json.loads(plaintext.decode())

            top = tk.Toplevel(self.root)
            top.title("Memories Unlocked ✨")
            top.geometry("500x450")
            top.configure(bg=COLORS["bg"])

            tk.Label(top, text="Secret Message 💌", font=("Segoe UI", 16, "bold"), bg=COLORS["bg"],
                     fg=COLORS["accent"]).pack(pady=15)
            text_box = tk.Text(top, height=10, bg="white", fg=COLORS["text"], font=("Segoe UI", 11), padx=10, pady=10,
                               relief="flat", bd=0)
            text_box.insert("1.0", data.get("text", ""))
            text_box.config(state="disabled")
            text_box.pack(padx=25, pady=10, fill="both", expand=True)

            if data.get("file_b64"):
                def save_file():
                    path = filedialog.asksaveasfilename(initialfile=data["file_name"])
                    if path:
                        with open(path, "wb") as f: f.write(base64.b64decode(data["file_b64"]))
                        messagebox.showinfo("Saved!", "File saved successfully 💾")

                ttk.Button(top, text="DOWNLOAD ATTACHMENT 📎", command=save_file).pack(pady=15)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to decrypt: {e}")

    def page_new_capsule(self, prefill_recipient=None):
        for w in self.content_area.winfo_children(): w.destroy()
        self.create_header(self.content_area, "Create Memory ✨")

        form = tk.Frame(self.content_area, bg="white", padx=25, pady=15, relief="flat")
        form.pack(fill="both", expand=True)

        tk.Label(form, text="Recipients (usernames, comma separated):", bg="white", fg=COLORS["text_dark"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 2))
        ent_recipients = ttk.Entry(form, width=50)
        ent_recipients.pack(anchor="w", fill="x", pady=(0, 10))

        if prefill_recipient:
            ent_recipients.insert(0, prefill_recipient)

        tk.Label(form, text="Unlock Date:", bg="white", fg=COLORS["text_dark"], font=("Segoe UI", 10, "bold")).pack(
            anchor="w", pady=(0, 2))
        ent_date = DateEntry(form, width=20, background=COLORS["accent"], foreground="white", borderwidth=2,
                             date_pattern="yyyy-mm-dd")
        ent_date.pack(anchor="w", pady=(0, 10))

        tk.Label(form, text="Your Message:", bg="white", fg=COLORS["text_dark"], font=("Segoe UI", 10, "bold")).pack(
            anchor="w", pady=(0, 2))
        text_frame = tk.Frame(form, bg="white")
        text_frame.pack(fill="both", expand=True, pady=(0, 10))
        scrollbar = ttk.Scrollbar(text_frame)
        scrollbar.pack(side="right", fill="y")
        txt_msg = tk.Text(text_frame, height=8, bg=COLORS["bg"], fg=COLORS["text"], relief="flat", padx=10, pady=10,
                          yscrollcommand=scrollbar.set)
        txt_msg.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=txt_msg.yview)

        self.file_path = None
        file_frame = tk.Frame(form, bg="white")
        file_frame.pack(fill="x", pady=5)
        lbl_file = tk.Label(file_frame, text="No file selected", bg="white", fg="#999", font=("Segoe UI", 9))
        lbl_file.pack(side="left", padx=10)

        def choose_file():
            self.file_path = filedialog.askopenfilename()
            if self.file_path: lbl_file.config(text="📎 " + os.path.basename(self.file_path), fg=COLORS["accent"])

        tk.Button(file_frame, text="Attach File (Optional)", command=choose_file, bg="white", fg=COLORS["accent"], bd=1,
                  relief="solid", font=("Segoe UI", 9)).pack(side="left")

        def submit():
            recipients = [r.strip() for r in ent_recipients.get().split(",") if r.strip()]
            date_str = ent_date.get_date().strftime("%Y-%m-%d") + " 00:00:00Z"
            msg = txt_msg.get("1.0", "end-1c")
            if not recipients:
                messagebox.showerror("Oops", "Who is this for? Please add a recipient!")
                return
            data_dict = {"text": msg}
            if self.file_path:
                try:
                    with open(self.file_path, "rb") as f:
                        data_dict["file_name"] = os.path.basename(self.file_path)
                        data_dict["file_b64"] = base64.b64encode(f.read()).decode()
                except Exception as e:
                    messagebox.showerror("File Error", f"Could not read file: {e}")
                    return
            raw_bytes = json.dumps(data_dict).encode()
            envelopes = {}
            for r in recipients:
                resp = server_call("get_public_key", {"username": r})
                if resp["status"] != "ok":
                    messagebox.showerror("Error", f"User '{r}' not found 😢")
                    return
                pub_pem = resp["public_key_pem"].encode()
                envelopes[r] = EncryptionManager.encrypt_for_recipient(pub_pem, raw_bytes)

            final_resp = server_call("send_capsule",
                                     {"sender": self.username, "recipients": recipients, "open_date": date_str,
                                      "envelopes": envelopes})
            if final_resp["status"] == "ok":
                messagebox.showinfo("Sent! 🕊️", "Your time capsule is on its way!")
                self.page_my_capsules()
            else:
                messagebox.showerror("Error", final_resp.get("error"))

        tk.Button(form, text="SEAL WITH LOVE 💌", command=submit, font=("Segoe UI", 12, "bold"), bg=COLORS["accent"],
                  fg="#ffffff",
                  activebackground=COLORS["accent_hover"], activeforeground="#ffffff", bd=0, pady=10,
                  cursor="hand2").pack(side="bottom", fill="x", pady=10)

    def page_notifications(self):
        for w in self.content_area.winfo_children(): w.destroy()
        self.create_header(self.content_area, "Notifications 🔔")
        resp = server_call("list_notifications", {"username": self.username})
        container = tk.Frame(self.content_area, bg=COLORS["bg"])
        container.pack(fill="both", expand=True)
        if resp["status"] == "ok":
            for n in resp["notifications"]:
                f = tk.Frame(container, bg="white", pady=10, padx=15)
                f.pack(fill="x", pady=5)
                tk.Frame(f, bg=COLORS["success"], width=4, height=30).pack(side="left", fill="y", padx=(0, 10))
                content = tk.Frame(f, bg="white")
                content.pack(side="left", fill="both", expand=True)
                tk.Label(content, text=n["created_at"][:16], fg="#999", bg="white", font=("Segoe UI", 9)).pack(
                    anchor="w")
                tk.Label(content, text=n["message"], fg=COLORS["text"], bg="white", font=("Segoe UI", 11)).pack(
                    anchor="w")
        else:
            tk.Label(self.content_area, text="No connection", bg=COLORS["bg"], fg="red").pack()


# --- MAIN ---
if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    root = tk.Tk()
    app = TimeSealGUI(root)
    root.mainloop()