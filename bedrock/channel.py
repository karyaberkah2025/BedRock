import json
import socket
import time

from .broker import MAX_LINE


def _encode(reply):
    try:
        return (json.dumps(reply, separators=(",", ":")) + "\n").encode()
    except (TypeError, ValueError):
        return b'{"id":null,"ok":false,"error":"INTERNAL"}\n'


def serve(path, broker, timeout=60):
    """Layani satu tamu lewat socket Unix.
    Mengembalikan alasan berhenti: EOF, TIMEOUT, atau DESTROY."""
    deadline = time.monotonic() + timeout
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        while True:
            try:
                s.connect(path)
                break
            except (FileNotFoundError, ConnectionRefusedError):
                if time.monotonic() > deadline:
                    return "TIMEOUT"
                time.sleep(0.1)
        s.settimeout(0.5)
        buf = b""
        while time.monotonic() < deadline:
            try:
                chunk = s.recv(4096)
            except socket.timeout:
                continue
            if not chunk:
                return "EOF"
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                s.sendall(_encode(broker.handle(line.rstrip(b"\r"))))
                if broker.should_destroy:
                    return "DESTROY"
            if len(buf) > MAX_LINE:   # framing hilang: jangan lanjut
                return "DESTROY"
        return "TIMEOUT"
    finally:
        s.close()
