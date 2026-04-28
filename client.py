# client.py
import tkinter as tk # For creating graphical user interfaces
from tkinter import ttk, filedialog, messagebox # For file dialogs, message boxes, themed tkinter widgets
from tkcalendar import DateEntry # calendar widget for the user to easily pick the capsule's unlock date.
import socket, struct, json, os, base64 # For network communications
from datetime import datetime # handle the time strings for capsule creation and unlock constraints.
from encryption_manager import EncryptionManager # Custom class responsible for encryption/decryption
from textblob import TextBlob # Used to analyze the sentiment of the text
import io # working with streams
from PIL import Image, ImageTk # For handling images

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 9009
ASSETS_DIR = "assets"
# Colors for styling
COLORS = {
    "bg": "#dcd5e5",  # Pale Lilac (General background)
    "panel": "#ffffff",  # White (Panels and text backgrounds)
    "sidebar": "#b7a8bd",  # Dusty Purple (Sidebar)
    "accent": "#7272b0",  # Violet Mist (Buttons and highlights)
    "accent_hover": "#2f3559",  # Indigo Night (Hover and headers)
    "text": "#2f3559", # Normal text (Deep blue-purple)
    "text_dark": "#090b0c", # Ink Shadow (Bold/important text)
    "success": "#81c784", # green for success
    "error": "#e57373", # red for errors
    "highlight": "#dcd5e5",
    "login_bg": "#2f3559", # Indigo Night (login screen)
    "login_fg": "#dcd5e5", # Pale Lilac (Light text on dark background)
    "login_btn": "#7272b0",
    "login_btn_text": "#ffffff"
}
# fonts
FONT_MAIN = ("Calibri", 12)
FONT_BOLD = ("Calibri", 12, "bold")
FONT_TITLE = ("Calibri", 26, "bold")

# AI MOOD
def analyze_capsule_mood(text):
    """
        The function analyzes the text of the capsule using AI and returns an appropriate emoji based on its positivity.
        Receives: text (str) - The message content of the capsule.
        Returns: str - An emoji representing the mood of the text.
        Decisionmaking: Uses TextBlob to calculate polarity and subjectivity, returning different emojis to give the recipient a hint about the message's vibe without revealing the content.
    """

    if not text.strip() or not any(char.isalnum() for char in text):
        return "⏳"

    analysis = TextBlob(text)
    pol = analysis.polarity
    sub = analysis.subjectivity

    if pol > 0.6:
        return "🤩"
    elif pol > 0.2:
        return "🌸"
    elif pol > -0.2:
        if sub > 0.6:
            return "💭"
        else:
            return "📝"
    elif pol > -0.6:
        return "🥺"
    else:
        return "🌧️"

# NETWORKING

def send_json(sock, obj):
    """
        The function packs a Python object into JSON format, calculates its length, and sends it via the socket.
        Receives: sock (socket) - The connection object, obj (dict) - The data to send.
        Returns: None.
    """
    data = json.dumps(obj).encode()
    sock.sendall(struct.pack("!I", len(data)))
    sock.sendall(data)

def recv_json(sock):
    """
        The function receives a message from the server, reads the length header, and reconstructs the JSON into a Python dictionary.
        Receives: sock (socket) - The connection object.
        Returns: dict - The decoded JSON data.
    """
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
    """
        The function opens a quick connection to the server, sends the action and data, receives the response, and closes the connection.
        Receives: action (str) - The name of the action to perform, payload (dict) - The data required for the action.
        Returns: dict - The response from the server.
    """
    try:
        s = socket.socket()
        s.settimeout(5)
        s.connect((SERVER_HOST, SERVER_PORT))
        send_json(s, {"action": action, "payload": payload})
        resp = recv_json(s)
        s.close()
        return resp
    except Exception as e:
        return {"status": "error", "error": "Server unavailable"}


# GUI CLASS
class TimeSealGUI:
    """
        Manages all client-side application screens, stores the current user's state,
        handles screen transitions, and links user actions to server requests.
    """
    def __init__(self, root):
        """
            The function acts as the constructor, configures the window, loads styles, and shows the login screen.
            Receives: root (tk.Tk) - The main Tkinter window object.
            Returns: None.
        """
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
        """
            The function defines the visual style of UI elements like buttons, text fields, and tables using defined colors and fonts.
            Receives: None.
            Returns: None.
        """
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
        """
            The function is used to transition between screens by clearing the current content from the main container.
            Receives: None.
            Returns: None.
        """
        for widget in self.main_container.winfo_children():
            widget.destroy()

    def create_header(self, parent, text, bg_color=COLORS["bg"]):
        """
            The function creates a stylized header with a decorative underline.
            Receives: parent (tk.Frame) - The frame to place the header in, text (str) - The header text, bg_color (str) - Background color.
            Returns: None.
        """
        lbl = tk.Label(parent, text=text, font=("Segoe UI", 20, "bold"), fg=COLORS["accent_hover"], bg=bg_color)
        lbl.pack(pady=(20, 5))
        line = tk.Frame(parent, height=3, bg=COLORS["highlight"], width=80)
        line.pack(pady=(0, 20))

    # SCREENS
    def show_login(self):
        """
            The function displays the login screen with username and password fields, and a button to register.
            Receives: None.
            Returns: None.
        """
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
            """
                The function creates a visually styled input field wrapper containing a label, a text entry, and a decorative underline.
                Receives: parent (tk.Frame) - The parent widget, label_text (str) - The text to display above the input,
                is_password (bool) - Whether to mask the input characters.
                Returns: tk.Entry - The created text entry widget.
            """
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
        """
            The function displays the registration screen, creates private and public encryption keys,
            and sends the public key along with registration details to the server.
            Receives: None.
            Returns: None.
        """
        self.clear_frame()
        self.main_container.configure(bg=COLORS["login_bg"])

        panel = tk.Frame(self.main_container, bg=COLORS["login_bg"], padx=50, pady=45, bd=1, relief="solid")
        panel.configure(highlightbackground=COLORS["login_fg"], highlightthickness=1, bd=0)
        panel.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(panel, text="Join Us 🌸", font=("Calibri", 36, "bold"), bg=COLORS["login_bg"],
                 fg=COLORS["login_fg"]).pack(pady=(0, 20))

        def create_styled_entry(parent, label_text, is_password=False):
            """
                The function creates a visually styled input field wrapper containing a label, a text entry, and a decorative underline.
                Receives: parent (tk.Frame) - The parent widget, label_text (str) - The text to display above the input, is_password (bool) - Whether to mask the input characters.
                Returns: tk.Entry - The created text entry widget.\
            """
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
            """
                The function handles the registration process by collecting form data,
                generating encryption keys, and sending the payload to the server.
                Receives: None.
                Returns: None.
            """
            messagebox.showwarning("warning! \n\n", "If you forget your password, your data cannot be recovered. keep your password safe.")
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
        """
            The function sends a login request to the server with the username and password.
            If successful, it ensures keys exist and redirects to the dashboard.
            Receives: None.
            Returns: None.
        """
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

    # DASHBOARD
    def show_dashboard(self):
        """
            The function displays the main dashboard after a successful login.
            Receives: None.
            Returns: None.
        """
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

    def show_user_profile(self, target_username):
            """
            The function fetches a user's statistical data from the server and displays a pop-up window with their join date, capsule count, and friends count.
            Receives: target_username (str) - The username of the profile to display.
            Returns: None.
            """
            resp = server_call("get_user_stats", {"username": target_username})

            if resp["status"] != "ok":
                messagebox.showerror("Error", f"Could not load profile: {resp.get('error')}")
                return

            stats = resp["stats"]

            try:
                date_part = str(stats["joined"]).split()[0]
                dt = datetime.strptime(date_part, "%Y-%m-%d")
                formatted_date = dt.strftime("%b %Y")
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

            # Choose avatar based on name characters
            avatars = ["🦊", "🦄", "🦉", "🦋", "🍄", "🐙", "🐞", "🦁", "🐨", "🐝"]
            avatar_char = avatars[sum(ord(c) for c in target_username) % len(avatars)]

            # Close button
            tk.Button(profile_win, text="✕", bg=bg_color, fg=fg_color, bd=0, font=("Arial", 14),
                      command=profile_win.destroy, cursor="hand2").place(x=310, y=10)
            # Avatar and name display
            tk.Label(profile_win, text=avatar_char, font=("Segoe UI Emoji", 80), bg=bg_color).pack(pady=(40, 10))
            tk.Label(profile_win, text=f"@{target_username}", font=("Calibri", 22, "bold"), bg=bg_color,
                     fg=accent_color).pack()
            # Small tag
            tag_text = "Time Sealer ⏳" if target_username != self.username else "That's You! ⭐"
            tk.Label(profile_win, text=tag_text, font=("Calibri", 10, "bold"), bg=COLORS.get("sidebar", "#1E1E1E"),
                     fg=fg_color, padx=10, pady=2).pack(pady=5)

            tk.Frame(profile_win, height=2, width=200, bg=COLORS.get("bg", "#121212")).pack(pady=15)

            # Statistics frame
            stats_frame = tk.Frame(profile_win, bg=bg_color)
            stats_frame.pack(pady=5)

            def make_stat(parent, val, label):
                f = tk.Frame(parent, bg=bg_color, padx=15)
                f.pack(side="left")
                tk.Label(f, text=str(val), font=("Calibri", 16, "bold"), bg=bg_color, fg=accent_color).pack()
                tk.Label(f, text=label, font=("Calibri", 10), bg=bg_color, fg="#999").pack()

            make_stat(stats_frame, stats["sent_count"], "Sent")
            make_stat(stats_frame, formatted_date, "Joined")
            make_stat(stats_frame, stats["friends_count"], "Friends")

            # Send message button (if it's not me)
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
        """
            The function displays a table of all capsules related to the user,
             fetching the list from the server and showing the status, sender, and opening date.
            Receives: None.
            Returns: None.
        """
        for w in self.content_area.winfo_children(): w.destroy()
        self.create_header(self.content_area, "My Collection 💌")

        table_frame = tk.Frame(self.content_area, bg="white", bd=1, relief="solid")
        table_frame.pack(fill="both", expand=True)

        cols = ("ID", "Sender", "Mood", "Open Date", "Status")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", height=15)

        self.tree.column("ID", width=50, anchor="center")
        self.tree.column("Sender", width=130)
        self.tree.column("Mood", width=60, anchor="center")  # עיצוב עמודת המצב רוח
        self.tree.column("Open Date", width=180)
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
                mood = c.get("mood", "⏳")
                self.tree.insert("", "end",
                                 values=(c.get("id", "?"), c["sender"], mood, c["open_date"], status_display),
                                 tags=(tag,))

        self.tree.tag_configure("locked", foreground="#9e9e9e")
        self.tree.tag_configure("unlocked", foreground=COLORS["accent_hover"], font=("Segoe UI", 10, "bold"))
        self.tree.bind("<Double-1>", self.try_open_capsule)

        self.tree.bind("<ButtonRelease-1>", self.on_tree_click)

        btn_frame = tk.Frame(self.content_area, bg=COLORS["bg"])
        btn_frame.pack(pady=20)
        ttk.Button(btn_frame, text="OPEN CAPSULE 🗝️", command=self.try_open_capsule).pack()

    def on_tree_click(self, event):
        """
            The function listens for clicks on the capsules table and
            opens the profile of the sender if the user clicks on the Sender column.
            Receives: event (tk.Event) - The mouse click event.
            Returns: None.
        """
        region = self.tree.identify("region", event.x, event.y)
        if region != "cell": return

        column = self.tree.identify_column(event.x)
        if column == "#2":  #  Sender
            item_id = self.tree.identify_row(event.y)
            if item_id:
                values = self.tree.item(item_id, "values")
                sender_name = values[1]
                self.show_user_profile(sender_name)

    def try_open_capsule(self, event=None):
        """
            The function attempts to open a capsule selected from the table. It sends a request to the server,
            and if the date has arrived, it receives the encrypted envelope and sends it to the decryption function.
            Receives: event (tk.Event, optional) - Triggered by button click or double-click.
            Returns: None.
        """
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
        """
            The function loads the user's private key, decrypts the envelope,
            and displays a pop-up window with the original message and any attached files.
            Receives: envelope (dict) - The encrypted data payload.
            Returns: None.
        """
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
                try:
                    # Decrypt the image from the encrypted data
                    img_bytes = base64.b64decode(data["file_b64"])
                    image = Image.open(io.BytesIO(img_bytes))
                    # Resize the image, so it doesn't take over the screen
                    image.thumbnail((300, 300))
                    photo = ImageTk.PhotoImage(image)
                    # Display the image on the screen
                    lbl_img = tk.Label(top, image=photo, bg=COLORS["bg"])
                    lbl_img.image = photo
                    lbl_img.pack(pady=15)

                except Exception as e:
                    # If the attached file is not an image (e.g., PDF), show a download button
                    def save_file():
                        path = filedialog.asksaveasfilename(initialfile=data["file_name"])
                        if path:
                            with open(path, "wb") as f: f.write(base64.b64decode(data["file_b64"]))
                            messagebox.showinfo("Saved!", "File saved successfully 💾")

                    ttk.Button(top, text="DOWNLOAD ATTACHMENT 📎", command=save_file).pack(pady=15)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to decrypt: {e}")

    def page_new_capsule(self, prefill_recipient=None):
        """
            The function displays the form to create a new time capsule,
            allowing input for recipients, date, time, text, and an attachment.
            It then encrypts the content for each recipient and sends it to the server.
            Receives: prefill_recipient (str, optional) - A username to prefill the recipient field.
            Returns: None.
        """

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

        # Unlock Time Selection
        tk.Label(form, text="Unlock Time:", bg="white",
                 fg=COLORS["text_dark"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 2))

        time_frame = tk.Frame(form, bg="white")
        time_frame.pack(anchor="w", pady=(0, 10))

        spin_hour = tk.Spinbox(time_frame, from_=0, to=23,
                               width=5, format="%02.0f")
        spin_hour.pack(side="left")

        tk.Label(time_frame, text=":", bg="white").pack(side="left")

        spin_minute = tk.Spinbox(time_frame, from_=0, to=59,
                                 width=5, format="%02.0f")
        spin_minute.pack(side="left")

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
            """
                The function opens a system dialog to choose a file from the computer to attach to the capsule.
                Receives: None.
                Returns: None.
            """
            self.file_path = filedialog.askopenfilename()
            if self.file_path: lbl_file.config(text="📎 " + os.path.basename(self.file_path), fg=COLORS["accent"])

        tk.Button(file_frame, text="Attach File (Optional)", command=choose_file, bg="white", fg=COLORS["accent"], bd=1,
                  relief="solid", font=("Segoe UI", 9)).pack(side="left")

        def submit():
            """
                The function collects all form data,
                encrypts the capsule for each recipient, and sends it to the server.
                Receives: None.
                Returns: None.
            """
            recipients = [r.strip() for r in ent_recipients.get().split(",") if r.strip()]
            selected_date = ent_date.get_date()
            hour = int(spin_hour.get())
            minute = int(spin_minute.get())

            open_datetime = datetime(
                selected_date.year,
                selected_date.month,
                selected_date.day,
                hour,
                minute
            )

            if open_datetime <= datetime.now():
                messagebox.showerror("Invalid Date", "You can't send a capsule to the past! ⏳")
                return

            date_str = open_datetime.strftime("%Y-%m-%d %H:%M:%S")

            msg = txt_msg.get("1.0", "end-1c")
            if not recipients:
                messagebox.showerror("Oops", "Who is this for? Please add a recipient!")
                return
            mood_emoji = analyze_capsule_mood(msg)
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

            final_resp = server_call("send_capsule", {
                "sender": self.username,
                "recipients": recipients,
                "open_date": date_str,
                "envelopes": envelopes,
                "mood": mood_emoji
            })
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
        """
            The function fetches the user's notification list from the server and displays them in a formatted list on the screen.
            Receives: None.
            Returns: None.
        """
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


# MAIN
if __name__ == "__main__":
    os.makedirs(ASSETS_DIR, exist_ok=True)
    root = tk.Tk()
    app = TimeSealGUI(root)
    root.mainloop()