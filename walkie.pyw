"""
walkie - local network chat + file drop
"""

import tkinter as tk
from tkinter import ttk, filedialog, simpledialog
import socket
import threading
import json
import os
import sys
import time
import struct
from pathlib import Path
from datetime import datetime

# config
BROADCAST_PORT = 52525
TCP_PORT = 52526
DISCOVERY_INTERVAL = 3
MAX_MESSAGES = 50
DOWNLOADS_DIR = Path.home() / "Downloads" / "walkie"
CONFIG_FILE = Path.home() / ".walkie_config.json"

class WalkieApp:
    def __init__(self, root):
        self.root = root
        self.root.title("walkie")
        self.root.geometry("340x550")
        self.root.configure(bg="#0d1117")
        self.root.resizable(True, True)
        self.root.minsize(300, 400)
        self.root.attributes('-topmost', True)

        # center on screen
        self.root.update_idletasks()
        x = (self.root.winfo_screenwidth() // 2) - 170
        y = (self.root.winfo_screenheight() // 2) - 275
        self.root.geometry(f"340x550+{x}+{y}")

        # load config
        self.config = self.load_config()
        self.username = self.config.get("username", socket.gethostname()[:12])
        self.alerts_enabled = self.config.get("alerts", True)

        self.peers = {}
        self.messages = []
        self.running = True
        self.current_channel = "all"
        self.minimized_to_tray = False

        # ensure downloads dir
        DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

        self.setup_ui()
        self.setup_network()
        self.setup_tray()

        # handle minimize
        self.root.bind("<Unmap>", self.on_minimize)
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def load_config(self):
        try:
            if CONFIG_FILE.exists():
                return json.loads(CONFIG_FILE.read_text())
        except:
            pass
        return {}

    def save_config(self):
        try:
            CONFIG_FILE.write_text(json.dumps({
                "username": self.username,
                "alerts": self.alerts_enabled
            }))
        except:
            pass

    def setup_ui(self):
        # header with channel selector
        header = tk.Frame(self.root, bg="#0d1117")
        header.pack(fill="x", padx=10, pady=(10, 5))

        # clickable username
        self.name_label = tk.Label(
            header, text=f"walkie",
            bg="#0d1117", fg="#58a6ff",
            font=('Consolas', 14, 'bold'),
            cursor="hand2"
        )
        self.name_label.pack(side="left")
        self.name_label.bind("<Button-1>", self.change_username)

        # online indicator
        self.online_label = tk.Label(
            header, text="",
            bg="#0d1117", fg="#3fb950",
            font=('Consolas', 9)
        )
        self.online_label.pack(side="right")

        # settings row
        settings_frame = tk.Frame(self.root, bg="#0d1117")
        settings_frame.pack(fill="x", padx=10, pady=(0, 5))

        # username display (clickable to change)
        self.handle_label = tk.Label(
            settings_frame, text=f"you: {self.username}",
            bg="#0d1117", fg="#8b949e",
            font=('Consolas', 9),
            cursor="hand2"
        )
        self.handle_label.pack(side="left")
        self.handle_label.bind("<Button-1>", self.change_username)

        # alerts toggle
        self.alerts_var = tk.BooleanVar(value=self.alerts_enabled)
        self.alerts_check = tk.Checkbutton(
            settings_frame,
            text="alerts",
            variable=self.alerts_var,
            command=self.toggle_alerts,
            bg="#0d1117",
            fg="#8b949e",
            selectcolor="#21262d",
            activebackground="#0d1117",
            activeforeground="#8b949e",
            font=('Consolas', 9),
            cursor="hand2"
        )
        self.alerts_check.pack(side="right")

        # channel selector
        channel_frame = tk.Frame(self.root, bg="#0d1117")
        channel_frame.pack(fill="x", padx=10, pady=(0, 5))

        tk.Label(
            channel_frame, text="to:",
            bg="#0d1117", fg="#666",
            font=('Consolas', 10)
        ).pack(side="left")

        self.channel_var = tk.StringVar(value="all")
        self.channel_combo = ttk.Combobox(
            channel_frame,
            textvariable=self.channel_var,
            values=["all"],
            state="readonly",
            width=20,
            font=('Consolas', 9)
        )
        self.channel_combo.pack(side="left", padx=(5, 0))
        self.channel_combo.bind("<<ComboboxSelected>>", self.on_channel_change)

        # transcript
        transcript_frame = tk.Frame(self.root, bg="#161b22", highlightbackground="#30363d", highlightthickness=1)
        transcript_frame.pack(fill="both", expand=True, padx=10, pady=5)

        self.transcript = tk.Text(
            transcript_frame,
            bg="#161b22",
            fg="#c9d1d9",
            font=('Consolas', 9),
            wrap="word",
            state="disabled",
            cursor="arrow",
            padx=8,
            pady=8,
            borderwidth=0,
            highlightthickness=0
        )
        self.transcript.pack(fill="both", expand=True)

        # configure tags for styling
        self.transcript.tag_configure("name", foreground="#58a6ff")
        self.transcript.tag_configure("time", foreground="#484f58")
        self.transcript.tag_configure("file", foreground="#3fb950")
        self.transcript.tag_configure("system", foreground="#8b949e", font=('Consolas', 8, 'italic'))
        self.transcript.tag_configure("bold", font=('Consolas', 9, 'bold'))
        self.transcript.tag_configure("italic", font=('Consolas', 9, 'italic'))
        self.transcript.tag_configure("bolditalic", font=('Consolas', 9, 'bold italic'))

        # message input
        input_frame = tk.Frame(self.root, bg="#0d1117")
        input_frame.pack(fill="x", padx=10, pady=5)

        self.msg_entry = tk.Entry(
            input_frame,
            bg="#21262d",
            fg="#c9d1d9",
            font=('Consolas', 10),
            insertbackground="#c9d1d9",
            relief="flat",
            borderwidth=0
        )
        self.msg_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 5))
        self.msg_entry.bind("<Return>", self.send_message)

        send_btn = tk.Button(
            input_frame,
            text="send",
            command=self.send_message,
            bg="#238636",
            fg="white",
            font=('Consolas', 9, 'bold'),
            relief="flat",
            padx=12,
            cursor="hand2",
            activebackground="#2ea043"
        )
        send_btn.pack(side="right")

        # drop zone
        self.drop_frame = tk.Frame(self.root, bg="#21262d", highlightbackground="#30363d", highlightthickness=1)
        self.drop_frame.pack(fill="x", padx=10, pady=(5, 10), ipady=12)

        self.drop_label = tk.Label(
            self.drop_frame,
            text="drop files here to send",
            bg="#21262d",
            fg="#484f58",
            font=('Consolas', 9),
            cursor="hand2"
        )
        self.drop_label.pack()
        self.drop_label.bind("<Button-1>", self.select_file)
        self.drop_frame.bind("<Button-1>", self.select_file)

        # setup drag-drop
        try:
            import windnd
            windnd.hook_dropfiles(self.root, self.on_file_drop)
        except ImportError:
            pass

    def setup_tray(self):
        """Setup system tray - disabled for now due to win32 conflicts"""
        self.tray_available = False
        self.tray_icon = None
        # tray disabled - was causing message receive issues
        # minimize just minimizes to taskbar instead

    def on_minimize(self, event=None):
        """Handle window minimize"""
        if self.root.state() == 'iconic':
            self.minimized_to_tray = True

    def show_from_tray(self):
        """Restore window"""
        self.minimized_to_tray = False
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def show_notification(self, title, message):
        """Show system notification when minimized"""
        if not self.alerts_enabled or not self.minimized_to_tray:
            return
        # notifications disabled for now - was causing win32 conflicts
        pass

    def change_username(self, event=None):
        """Prompt for new username"""
        new_name = simpledialog.askstring(
            "set handle",
            "enter your handle:",
            initialvalue=self.username,
            parent=self.root
        )
        if new_name and new_name.strip():
            self.username = new_name.strip()[:16]
            self.handle_label.config(text=f"you: {self.username}")
            self.save_config()
            self.add_system_message(f"handle changed to {self.username}")

    def toggle_alerts(self):
        """Toggle notification alerts"""
        self.alerts_enabled = self.alerts_var.get()
        self.save_config()

    def setup_network(self):
        # UDP socket for discovery
        self.udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.udp_sock.bind(('', BROADCAST_PORT))
        self.udp_sock.settimeout(1)

        # TCP socket for messages/files
        self.tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.tcp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.tcp_sock.bind(('', TCP_PORT))
        self.tcp_sock.listen(5)

        self.local_ip = self.get_local_ip()

        # start threads
        threading.Thread(target=self.broadcast_presence, daemon=True).start()
        threading.Thread(target=self.listen_broadcasts, daemon=True).start()
        threading.Thread(target=self.listen_tcp, daemon=True).start()
        threading.Thread(target=self.cleanup_peers, daemon=True).start()

        self.add_system_message(f"you are {self.username} @ {self.local_ip}")

    def get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"

    def broadcast_presence(self):
        while self.running:
            try:
                msg = json.dumps({"type": "presence", "name": self.username})
                self.udp_sock.sendto(msg.encode(), ('<broadcast>', BROADCAST_PORT))
            except:
                pass
            time.sleep(DISCOVERY_INTERVAL)

    def listen_broadcasts(self):
        while self.running:
            try:
                data, addr = self.udp_sock.recvfrom(1024)
                if addr[0] == self.local_ip:
                    continue

                msg = json.loads(data.decode())
                if msg["type"] == "presence":
                    name = msg["name"]
                    ip = addr[0]

                    is_new = ip not in self.peers
                    old_name = self.peers.get(ip, {}).get("name")
                    self.peers[ip] = {"name": name, "last_seen": time.time()}

                    if is_new:
                        self.root.after(0, self.update_peers_ui)
                        self.root.after(0, lambda n=name: self.add_system_message(f"{n} joined"))
                        self.show_notification("walkie", f"{name} joined")
                    elif old_name and old_name != name:
                        # name changed
                        self.root.after(0, self.update_peers_ui)
                        self.root.after(0, lambda o=old_name, n=name: self.add_system_message(f"{o} is now {n}"))
            except socket.timeout:
                pass
            except:
                pass

    def listen_tcp(self):
        while self.running:
            try:
                conn, addr = self.tcp_sock.accept()
                threading.Thread(target=self.handle_connection, args=(conn, addr), daemon=True).start()
            except:
                pass

    def handle_connection(self, conn, addr):
        try:
            # ignore messages from self
            if addr[0] == self.local_ip:
                conn.close()
                return

            # read header (4 bytes length + json header)
            header_len = struct.unpack('>I', conn.recv(4))[0]
            header = json.loads(conn.recv(header_len).decode())

            sender_name = self.peers.get(addr[0], {}).get("name", addr[0])

            if header["type"] == "message":
                self.root.after(0, lambda: self.add_message(sender_name, header["content"]))
                self.show_notification(f"walkie - {sender_name}", header["content"][:50])

            elif header["type"] == "file":
                filename = header["filename"]
                filesize = header["filesize"]

                # receive file
                filepath = DOWNLOADS_DIR / filename

                # handle duplicate names
                counter = 1
                while filepath.exists():
                    stem = Path(filename).stem
                    suffix = Path(filename).suffix
                    filepath = DOWNLOADS_DIR / f"{stem}_{counter}{suffix}"
                    counter += 1

                received = 0
                with open(filepath, 'wb') as f:
                    while received < filesize:
                        chunk = conn.recv(min(8192, filesize - received))
                        if not chunk:
                            break
                        f.write(chunk)
                        received += len(chunk)

                self.root.after(0, lambda: self.add_file_message(sender_name, filepath.name))
                self.show_notification(f"walkie - {sender_name}", f"sent {filepath.name}")

        except Exception as e:
            pass
        finally:
            conn.close()

    def cleanup_peers(self):
        while self.running:
            time.sleep(10)
            now = time.time()
            stale = [ip for ip, p in self.peers.items() if now - p["last_seen"] > 15]
            for ip in stale:
                name = self.peers[ip]["name"]
                del self.peers[ip]
                self.root.after(0, self.update_peers_ui)
                self.root.after(0, lambda n=name: self.add_system_message(f"{n} left"))

    def update_peers_ui(self):
        # update channel dropdown
        channels = ["all"] + [p["name"] for p in self.peers.values()]
        self.channel_combo['values'] = channels

        # update online count
        count = len(self.peers)
        self.online_label.config(text=f"{count} online" if count else "")

    def on_channel_change(self, event=None):
        self.current_channel = self.channel_var.get()

    def send_message(self, event=None):
        msg = self.msg_entry.get().strip()
        if not msg:
            return

        self.msg_entry.delete(0, tk.END)
        self.add_message("you", msg, is_self=True)

        # determine targets
        if self.current_channel == "all":
            targets = list(self.peers.keys())
        else:
            targets = [ip for ip, p in self.peers.items() if p["name"] == self.current_channel]

        for ip in targets:
            threading.Thread(target=self.send_to_peer, args=(ip, "message", msg), daemon=True).start()

    def send_to_peer(self, ip, msg_type, content, filepath=None):
        # don't send to self
        if ip == self.local_ip:
            return
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((ip, TCP_PORT))

            if msg_type == "message":
                header = json.dumps({"type": "message", "content": content})
            elif msg_type == "file":
                filesize = os.path.getsize(filepath)
                header = json.dumps({
                    "type": "file",
                    "filename": os.path.basename(filepath),
                    "filesize": filesize
                })

            # send header
            header_bytes = header.encode()
            sock.send(struct.pack('>I', len(header_bytes)))
            sock.send(header_bytes)

            # send file data if applicable
            if msg_type == "file":
                with open(filepath, 'rb') as f:
                    while chunk := f.read(8192):
                        sock.send(chunk)

            sock.close()
        except Exception as e:
            self.root.after(0, lambda: self.add_system_message(f"failed to send to {ip}"))

    def select_file(self, event=None):
        filepath = filedialog.askopenfilename(title="select file to send")
        if filepath:
            self.send_file(filepath)

    def on_file_drop(self, files):
        for f in files:
            filepath = f.decode() if isinstance(f, bytes) else f
            self.send_file(filepath)

    def send_file(self, filepath):
        filename = os.path.basename(filepath)
        filesize = os.path.getsize(filepath)
        size_str = self.format_size(filesize)

        self.add_message("you", f"sent {filename} ({size_str})", is_self=True, is_file=True)

        # determine targets
        if self.current_channel == "all":
            targets = list(self.peers.keys())
        else:
            targets = [ip for ip, p in self.peers.items() if p["name"] == self.current_channel]

        for ip in targets:
            threading.Thread(target=self.send_to_peer, args=(ip, "file", None, filepath), daemon=True).start()

    def format_size(self, size):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"

    def parse_markdown(self, text):
        """Parse markdown and return list of (text, tags) tuples"""
        import re
        result = []

        # pattern for ***bold italic***, **bold**, *italic*
        pattern = r'(\*\*\*(.+?)\*\*\*|\*\*(.+?)\*\*|\*(.+?)\*)'

        last_end = 0
        for match in re.finditer(pattern, text):
            # add text before match
            if match.start() > last_end:
                result.append((text[last_end:match.start()], None))

            # determine which group matched
            if match.group(2):  # ***bold italic***
                result.append((match.group(2), "bolditalic"))
            elif match.group(3):  # **bold**
                result.append((match.group(3), "bold"))
            elif match.group(4):  # *italic*
                result.append((match.group(4), "italic"))

            last_end = match.end()

        # add remaining text
        if last_end < len(text):
            result.append((text[last_end:], None))

        return result if result else [(text, None)]

    def add_message(self, sender, content, is_self=False, is_file=False):
        timestamp = datetime.now().strftime("%H:%M")

        self.transcript.config(state="normal")

        self.transcript.insert("end", f"{timestamp} ", "time")
        self.transcript.insert("end", f"{sender}: ", "name")

        if is_file:
            self.transcript.insert("end", f"{content}\n", "file")
        else:
            # parse markdown formatting
            parts = self.parse_markdown(content)
            for text, tag in parts:
                if tag:
                    self.transcript.insert("end", text, tag)
                else:
                    self.transcript.insert("end", text)
            self.transcript.insert("end", "\n")

        self.transcript.config(state="disabled")
        self.transcript.see("end")

        # trim to max messages
        self.trim_transcript()

    def add_file_message(self, sender, filename):
        self.add_message(sender, f"sent {filename}", is_file=True)

    def add_system_message(self, content):
        self.transcript.config(state="normal")
        self.transcript.insert("end", f"  {content}\n", "system")
        self.transcript.config(state="disabled")
        self.transcript.see("end")
        self.trim_transcript()

    def trim_transcript(self):
        self.transcript.config(state="normal")
        lines = int(self.transcript.index('end-1c').split('.')[0])
        if lines > MAX_MESSAGES + 5:
            self.transcript.delete("1.0", f"{lines - MAX_MESSAGES}.0")
        self.transcript.config(state="disabled")

    def on_closing(self):
        self.running = False
        try:
            self.udp_sock.close()
            self.tcp_sock.close()
        except:
            pass
        self.root.destroy()

def setup_firewall():
    """Try to add firewall rules on first run"""
    import subprocess
    import ctypes

    # check if we're admin
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin()
    except:
        is_admin = False

    if not is_admin:
        # not admin, skip firewall setup
        return

    # try to add rules (will fail silently if they exist)
    try:
        subprocess.run([
            'netsh', 'advfirewall', 'firewall', 'add', 'rule',
            'name=walkie-tcp', 'dir=in', 'action=allow',
            'protocol=tcp', 'localport=52526'
        ], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        subprocess.run([
            'netsh', 'advfirewall', 'firewall', 'add', 'rule',
            'name=walkie-udp', 'dir=in', 'action=allow',
            'protocol=udp', 'localport=52525'
        ], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    except:
        pass

if __name__ == "__main__":
    setup_firewall()
    root = tk.Tk()
    app = WalkieApp(root)
    root.mainloop()
