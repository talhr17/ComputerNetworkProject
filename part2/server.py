import socket
import threading
import re  # used for validating client names (alphanumeric/underscore/hyphen)

HOST = "127.0.0.1"
PORT = 10000

# name -> socket
clients_by_name: dict[str, socket.socket] = {}

# name -> peer_name  (למשל: chat_peer["tal"] = "dor")
chat_peer: dict[str, str] = {}

lock = threading.Lock()


def send_line(sock: socket.socket, line: str) -> bool:
    """Send a single line (adds newline) in a safe way.

    Returns True on success, False on failure. We avoid raising here so callers
    can continue cleaning up sockets even if the peer disconnected.
    """
    try:
        sock.sendall((line + "\n").encode("utf-8"))
        return True
    except Exception as e:
        # Log the send error but do not raise (caller will handle connection cleanup)
        print(f"[!] send_line error: {e}")
        return False


def recv_line(sock: socket.socket) -> str | None:
    data = b""
    while True:
        chunk = sock.recv(1024)
        if not chunk:
            return None
        data += chunk
        if b"\n" in data:
            line, _rest = data.split(b"\n", 1)
            return line.decode("utf-8", errors="replace").strip()


def handle_client(client_sock: socket.socket, client_addr):
    name = None
    try:
        send_line(client_sock, "INFO Please register: HELLO <name>")

        # חייב HELLO ראשון
        line = recv_line(client_sock)
        if line is None:
            return

        parts = line.split(maxsplit=1)
        # Normalize command names to be case-insensitive
        if len(parts) != 2 or parts[0].upper() != "HELLO":
            send_line(client_sock, "ERR EXPECTED_HELLO")
            return

        requested_name = parts[1].strip()
        # Validate requested name: 1-32 chars of letters/digits/_/- to avoid odd input
        if not re.match(r'^[A-Za-z0-9_-]{1,32}$', requested_name):
            send_line(client_sock, "ERR BAD_NAME")
            return

        with lock:
            if requested_name in clients_by_name:
                send_line(client_sock, "ERR NAME_TAKEN")
                return
            clients_by_name[requested_name] = client_sock
            name = requested_name

        send_line(client_sock, "OK HELLO")
        print(f"[+] {name} registered from {client_addr}")
        # Broadcast updated user list to all connected clients
        with lock:
            users = ",".join(sorted(clients_by_name.keys()))
            for s in list(clients_by_name.values()):
                try:
                    send_line(s, f"USERS {users}")
                except Exception:
                    pass

        # לולאת פקודות
        while True:
            line = recv_line(client_sock)
            if line is None:
                break
            if not line:
                continue

            # Parse command and normalize it to uppercase for case-insensitive handling
            cmd, *rest = line.split(maxsplit=1)
            cmd_upper = cmd.upper()
            arg = rest[0] if rest else ""

            if cmd_upper == "CHAT_WITH":
                other = arg.strip()
                if not other:
                    send_line(client_sock, "ERR BAD_REQUEST")
                    continue

                with lock:
                    other_sock = clients_by_name.get(other)

                    if other_sock is None:
                        send_line(client_sock, "ERR USER_NOT_FOUND")
                        continue

                    # Establish a logical bidirectional chat mapping
                    chat_peer[name] = other
                    chat_peer[other] = name

                send_line(client_sock, f"OK CHAT_WITH {other}")
                # Log mapping on server console
                print(f"[CHAT_WITH] {name} <-> {other}")
                # Note: we do not forward any immediate message here; the client
                # will send the message line separately when present.
            elif cmd_upper == "MSG":
                text = arg.strip()
                if not text:
                    send_line(client_sock, "ERR EMPTY_MSG")
                    continue

                with lock:
                    peer = chat_peer.get(name)
                    peer_sock = clients_by_name.get(peer) if peer else None

                if not peer or not peer_sock:
                    send_line(client_sock, "ERR NO_ACTIVE_CHAT")
                    continue

                # Log the message and attempt delivery
                print(f"[MSG] {name} -> {peer}: {text}")
                ok = send_line(peer_sock, f"FROM {name} {text}")
                if not ok:
                    print(f"[!] Failed to deliver message from {name} to {peer}")

            elif cmd_upper == "BYE":
                send_line(client_sock, "OK BYE")
                break

            else:
                send_line(client_sock, "ERR NOT_IMPLEMENTED_YET")

    except ConnectionResetError:
        pass
    except Exception as e:
        print(f"[!] Error with {client_addr}: {e}")
    finally:
        # ניקוי
        if name is not None:
            with lock:
                # הסר לקוח
                if clients_by_name.get(name) is client_sock:
                    clients_by_name.pop(name, None)

                # הסר התאמת צ'אט (וגם מהצד השני)
                peer = chat_peer.pop(name, None)
                if peer is not None and chat_peer.get(peer) == name:
                    chat_peer.pop(peer, None)

                # Broadcast updated user list after removal
                users = ",".join(sorted(clients_by_name.keys()))
                for s in list(clients_by_name.values()):
                    try:
                        send_line(s, f"USERS {users}")
                    except Exception:
                        pass

            print(f"[-] {name} disconnected")

        try:
            client_sock.close()
        except Exception:
            pass


def main():
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((HOST, PORT))
    server_sock.listen(10)
    print(f"Server listening on {HOST}:{PORT}")

    while True:
        client_sock, client_addr = server_sock.accept()
        threading.Thread(target=handle_client, args=(client_sock, client_addr), daemon=True).start()


if __name__ == "__main__":
    main()
