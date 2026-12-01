import os
import socket


def notify(message):
    address = os.environ.get("NOTIFY_SOCKET")
    if address:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.sendto(
                message.encode(),
                address.replace("@", "\0", 1) if address.startswith("@") else address,
            )
