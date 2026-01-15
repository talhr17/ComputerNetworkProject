import socket
import threading
import re
from typing import Dict, Optional

HOST = "127.0.0.1"
PORT = 10000

clients: Dict[str, socket.socket] = {}
peer_of: Dict[str, str] = {}
lock = threading.Lock()

NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def send_line(sock: socket.socket, line: str) -> bool:
    try:
        sock.sendall((line + "\n").encode("utf-8"))
        return True
    except OSError as e:
        print(f"[send error] {e}")
        return False


def broadcast_users() -> None:
    with lock:
        users = ",".join(sorted(clients.keys()))
        socks = list(clients.values())
    for s in socks:
        send_line(s, f"USERS {users}")


def handle_client(sock: socket.socket, addr) -> None:
    name: Optional[str] = None
    buf = b""

    def recv_line() -> Optional[str]:
        nonlocal buf
        while b"\n" not in buf:
            chunk = sock.recv(1024)
            if not chunk:
                return None
            buf += chunk
        line, buf = buf.split(b"\n", 1)
        return line.decode("utf-8", errors="replace").strip()

    try:
        send_line(sock, "INFO Please register: HELLO <name>")
        line = recv_line()
        if line is None:
            return

        cmd, *rest = line.split(maxsplit=1)
        if cmd.upper() != "HELLO" or not rest:
            send_line(sock, "ERR EXPECTED_HELLO")
            return

        requested = rest[0].strip()
        if not NAME_RE.match(requested):
            send_line(sock, "ERR BAD_NAME")
            return

        with lock:
            if requested in clients:
                send_line(sock, "ERR NAME_TAKEN")
                return
            clients[requested] = sock
            name = requested

        send_line(sock, "OK HELLO")
        print(f"[+] {name} from {addr}")
        broadcast_users()

        while True:
            line = recv_line()
            if line is None:
                break
            if not line:
                continue

            cmd, *rest = line.split(maxsplit=1)
            cmd = cmd.upper()
            arg = rest[0] if rest else ""

            if cmd == "CHAT_WITH":
                other = arg.strip()
                with lock:
                    other_sock = clients.get(other)
                if not other_sock:
                    send_line(sock, "ERR USER_NOT_FOUND")
                    continue

                with lock:
                    peer_of[name] = other
                    peer_of[other] = name  # אם לא רוצים “לכפות” על השני – פשוט תסיר את השורה הזו

                send_line(sock, f"OK CHAT_WITH {other}")
                print(f"[CHAT_WITH] {name} <-> {other}")

            elif cmd == "MSG":
                text = arg.strip()
                if not text:
                    send_line(sock, "ERR EMPTY_MSG")
                    continue

                with lock:
                    peer = peer_of.get(name)
                    peer_sock = clients.get(peer) if peer else None

                if not peer_sock:
                    send_line(sock, "ERR NO_ACTIVE_CHAT")
                    continue

                send_line(peer_sock, f"FROM {name} {text}")

            elif cmd == "BYE":
                send_line(sock, "OK BYE")
                break

            else:
                send_line(sock, "ERR NOT_IMPLEMENTED_YET")

    except (ConnectionResetError, OSError):
        pass
    finally:
        if name:
            with lock:
                clients.pop(name, None)
                peer = peer_of.pop(name, None)
                if peer and peer_of.get(peer) == name:
                    peer_of.pop(peer, None)
            broadcast_users()
            print(f"[-] {name} disconnected")
        try:
            sock.close()
        except OSError:
            pass


def main() -> None:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(10)
    print(f"Server listening on {HOST}:{PORT}")

    while True:
        c, addr = srv.accept()
        threading.Thread(target=handle_client, args=(c, addr), daemon=True).start()


if __name__ == "__main__":
    main()
