import socket
import threading
import time
import re
import argparse
import tkinter as tk
from tkinter import messagebox, scrolledtext, simpledialog, font as tkfont
from typing import Optional, List

SERVER_IP = "127.0.0.1"   # מחשב אחד לפיתוח. בשני מחשבים: IP של השרת
PORT = 10000


def recv_loop(sock: socket.socket):
    """Thread שמקבל כל מה שמגיע מהשרת ומדפיס למסך."""
    while True:
        try:
            data = sock.recv(4096)
            if not data:
                print("\n[Disconnected by server]")
                break
            print("\n" + data.decode("utf-8", errors="replace").strip())
        except Exception:
            break


def _pick_message_field(header: List[str]) -> Optional[str]:
    """
    Prefer 'message'. If not present, try common alternatives.
    """
    lowered = [h.strip().lower() for h in header]
    candidates = ["message", "msg", "payload", "data", "text", "body"]
    for c in candidates:
        if c in lowered:
            return header[lowered.index(c)]
    return None


# If you need to send messages programmatically, use the shorthand '<name>: <message>' or implement a separate script.

class GUIClient:
    def __init__(self, master):
        self.master = master
        master.title('Chat GUI Client')

        # Styling
        self.bg_color = "#0f1724"  # dark navy
        self.fg_color = "#E6EEF6"
        self.accent = "#4f9dff"
        self.system_color = "#94A3B8"
        self.sent_color = "#86efac"
        self.recv_color = "#ffd6a5"
        self.font_main = tkfont.Font(family="Segoe UI", size=10)
        self.font_bold = tkfont.Font(family="Segoe UI", size=10, weight="bold")
        master.configure(bg=self.bg_color)

        frm_conn = tk.Frame(master, bg=self.bg_color)
        frm_conn.pack(fill='x', padx=8, pady=4)

        tk.Label(frm_conn, text='Name:', bg=self.bg_color, fg=self.fg_color, font=self.font_main).pack(side='left')
        self.name_var = tk.StringVar()
        tk.Entry(frm_conn, textvariable=self.name_var, width=16, bg='#071226', fg=self.fg_color, insertbackground=self.fg_color, font=self.font_main).pack(side='left', padx=4)

        tk.Label(frm_conn, text='Server:', bg=self.bg_color, fg=self.fg_color, font=self.font_main).pack(side='left', padx=(8,0))
        self.server_var = tk.StringVar(value=SERVER_IP)
        tk.Entry(frm_conn, textvariable=self.server_var, width=16, bg='#071226', fg=self.fg_color, insertbackground=self.fg_color, font=self.font_main).pack(side='left', padx=4)

        tk.Label(frm_conn, text='Port:', bg=self.bg_color, fg=self.fg_color, font=self.font_main).pack(side='left')
        self.port_var = tk.IntVar(value=PORT)
        tk.Entry(frm_conn, textvariable=self.port_var, width=6, bg='#071226', fg=self.fg_color, insertbackground=self.fg_color, font=self.font_main).pack(side='left', padx=4)

        self.btn_connect = tk.Button(frm_conn, text='Connect', command=self.connect, bg=self.accent, fg='#012', activebackground='#3a7be6', font=self.font_bold)
        self.btn_connect.pack(side='right')

        self.btn_disconnect = tk.Button(frm_conn, text='Disconnect', command=self.disconnect, bg='#283046', fg=self.fg_color, activebackground='#3a3f57', font=self.font_main)
        self.btn_disconnect.pack(side='right', padx=(0,6))

        frm_main = tk.Frame(master)
        frm_main.pack(fill='both', expand=True, padx=8, pady=4)

        frm_users = tk.Frame(frm_main, bg=self.bg_color)
        frm_users.pack(side='left', fill='y')
        self.lst_users = tk.Listbox(frm_users, width=20, bg='#071226', fg=self.fg_color, selectbackground=self.accent, selectforeground='#001', font=self.font_main, highlightthickness=0)
        self.lst_users.pack(side='top', fill='y')
        self.btn_message = tk.Button(frm_users, text='Message', command=self.on_message_selected, bg='#2b3444', fg=self.fg_color, activebackground='#3a3f57', font=self.font_main)
        self.btn_message.pack(side='top', fill='x', pady=(8,0))

        self.txt_messages = scrolledtext.ScrolledText(frm_main, state='disabled', bg='#071226', fg=self.fg_color, font=self.font_main, insertbackground=self.fg_color, relief='flat')
        self.txt_messages.pack(side='left', fill='both', expand=True, padx=(8,0))
        # Message tags for coloring
        self.txt_messages.tag_config('system', foreground=self.system_color, font=self.font_main)
        self.txt_messages.tag_config('recv', foreground=self.recv_color, font=self.font_main)
        self.txt_messages.tag_config('sent', foreground=self.sent_color, font=self.font_main)
        self.txt_messages.tag_config('info', foreground=self.accent, font=self.font_bold)

        frm_in = tk.Frame(master)
        frm_in.pack(fill='x', padx=8, pady=4)

        self.entry = tk.Entry(frm_in, bg='#071226', fg=self.fg_color, insertbackground=self.fg_color, font=self.font_main)
        self.entry.pack(side='left', fill='x', expand=True)
        self.entry.bind('<Return>', self.on_send)

        self.btn_send = tk.Button(frm_in, text='Send', command=self.on_send, bg=self.accent, fg='#012', activebackground='#3a7be6', font=self.font_bold)
        self.btn_send.pack(side='right')

        self.sock = None
        self.recv_thread = None
        self.running = False

    def log(self, msg: str, tag: str = 'system'):
        self.txt_messages.config(state='normal')
        self.txt_messages.insert('end', msg + '\n', tag)
        self.txt_messages.see('end')
        self.txt_messages.config(state='disabled')

    def connect(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror('Error', 'Name cannot be empty')
            return
        server = self.server_var.get().strip()
        port = int(self.port_var.get())

        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((server, port))
        except Exception as e:
            messagebox.showerror('Error', f'Connection failed: {e}')
            return

        try:
            first = self.sock.recv(4096)
            if first:
                self.log(first.decode('utf-8', errors='replace').strip())
        except Exception:
            pass

        self.sock.sendall(f'HELLO {name}\n'.encode('utf-8'))
        reply = self.sock.recv(4096)
        if not reply:
            messagebox.showerror('Error', 'No reply after HELLO')
            return
        self.log('Server: ' + reply.decode('utf-8', errors='replace').strip())

        self.running = True
        self.recv_thread = threading.Thread(target=self.recv_loop, daemon=True)
        self.recv_thread.start()

        self.btn_connect.config(state='disabled')

    def recv_loop(self):
        buffer = b''
        while self.running:
            try:
                data = self.sock.recv(4096)
                if not data:
                    self.log('[Disconnected by server]')
                    break
                buffer += data
                while b'\n' in buffer:
                    line, buffer = buffer.split(b'\n', 1)
                    self.handle_line(line.decode('utf-8', errors='replace').strip())
            except Exception as e:
                self.log(f'[Recv error] {e}')
                break
        self.running = False
        try:
            self.sock.close()
        except Exception:
            pass
        self.btn_connect.config(state='normal')

    def handle_line(self, line: str):
        if line.startswith('USERS '):
            users = line[len('USERS '):].strip().split(',') if line[len('USERS '):].strip() else []
            self.update_users(users)
            return
        # Colorize messages: FROM <name> <msg> -> received
        if line.startswith('FROM '):
            parts = line.split(' ', 2)
            if len(parts) >= 3:
                sender = parts[1]
                text = parts[2]
                self.log(f'{sender}: {text}', tag='recv')
                return
        # Server/info messages or OKs
        if line.startswith('Server:') or line.startswith('INFO') or line.startswith('[Disconnected') or line.startswith('OK'):
            self.log(line, tag='info')
            return
        # Fallback: system tag
        self.log(line, tag='system')

    def update_users(self, users):
        self.lst_users.delete(0, 'end')
        for u in users:
            self.lst_users.insert('end', u)

    def on_message_selected(self):
        # Send a message to the selected user using a small dialog
        sel_idx = self.lst_users.curselection()
        if not sel_idx:
            messagebox.showinfo('Info', 'Select a user first')
            return
        target = self.lst_users.get(sel_idx)
        msg = simpledialog.askstring('Message', f'Message to {target}:')
        if not msg:
            return
        try:
            self.sock.sendall((f'CHAT_WITH {target}\n').encode('utf-8'))
            escaped = msg.replace('\r', '\\r').replace('\n', '\\n')
            self.sock.sendall((f'MSG {escaped}\n').encode('utf-8'))
            self.log(f'[Sent to {target}] {msg}')
        except Exception as e:
            self.log(f'[Send error] {e}')

    def on_send(self, event=None):
        text = self.entry.get().strip()
        if not text:
            return
        if ':' in text and not text.startswith(':'):
            parts = text.split(':', 1)
            target = parts[0].strip()
            msg = parts[1].strip()
            if not target:
                messagebox.showerror('Error', 'Invalid shorthand. Use: <name>: <message>')
                return
            try:
                self.sock.sendall((f'CHAT_WITH {target}\n').encode('utf-8'))
                if msg:
                    escaped = msg.replace('\r', '\\r').replace('\n', '\\n')
                    self.sock.sendall((f'MSG {escaped}\n').encode('utf-8'))
            except Exception as e:
                self.log(f'[Send error] {e}')
        else:
            sel = None
            try:
                sel_idx = self.lst_users.curselection()
                if sel_idx:
                    sel = self.lst_users.get(sel_idx)
            except Exception:
                sel = None
            if sel:
                msg = text
                try:
                    self.sock.sendall((f'CHAT_WITH {sel}\n').encode('utf-8'))
                    escaped = msg.replace('\r', '\\r').replace('\n', '\\n')
                    self.sock.sendall((f'MSG {escaped}\n').encode('utf-8'))
                except Exception as e:
                    self.log(f'[Send error] {e}')
            else:
                messagebox.showinfo('Info', "Select a user or use '<name>: <message>' format")
        self.entry.delete(0, 'end')

    def disconnect(self):
        if self.sock:
            try:
                self.sock.sendall(b'BYE\n')
            except Exception:
                pass
            try:
                self.sock.close()
            except Exception:
                pass
            self.running = False
            self.btn_connect.config(state='normal')
            self.log('[Disconnected]')


def cli_main():
    name = input("Enter your name: ").strip()
    if not name:
        print("Name cannot be empty")
        return

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((SERVER_IP, PORT))

    # מקבלים את הודעת ה-INFO הראשונית (אם קיימת)
    try:
        first = sock.recv(4096)
        if first:
            print(first.decode("utf-8", errors="replace").strip())
    except Exception:
        pass

    # רישום שם
    sock.sendall(f"HELLO {name}\n".encode("utf-8"))
    reply = sock.recv(4096)
    print("Server:", reply.decode("utf-8", errors="replace").strip())

    # מתחילים thread שמקשיב לשרת
    threading.Thread(target=recv_loop, args=(sock,), daemon=True).start()

    print("\nCommands:")
    print("  <name>: <text>        (shorthand — sends message to <name>)")
    print("  BYE\n")

    while True:
        cmd = input("> ").strip()
        if not cmd:
            continue

        # Shorthand: <name>: <message>
        first_word = cmd.split(maxsplit=1)[0].upper()

        # Handle shorthand form
        if ":" in cmd and not cmd.startswith(":"):
            parts = cmd.split(":", 1)
            target = parts[0].strip()
            text = parts[1].strip()
            if not target:
                print("Invalid shorthand format. Use: <name>: <message>")
                continue

            # Establish logical chat peer on the server
            sock.sendall((f"CHAT_WITH {target}\n").encode("utf-8"))
            # If there is message text, send it to the peer
            if text:
                # Avoid raw newlines in payload
                text = text.replace("\r", "\\r").replace("\n", "\\n")
                sock.sendall((f"MSG {text}\n").encode("utf-8"))
            continue

        # BYE: send to server and exit
        if cmd.upper() == "BYE":
            sock.sendall(b"BYE\n")
            break

        # Unknown command
        print("Unknown command. Use '<name>: <message>' or 'BYE'.")

    sock.close()
    print("Client closed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--cli', action='store_true', help='Run CLI client instead of GUI')
    args = parser.parse_args()

    if args.cli:
        cli_main()
    else:
        root = tk.Tk()
        app = GUIClient(root)
        root.mainloop()
