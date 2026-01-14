import socket
import threading
import time
import re
import argparse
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
        from gui_client import GUIClient
        import tkinter as tk
        root = tk.Tk()
        app = GUIClient(root)
        root.mainloop()
