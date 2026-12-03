import os
import socket
import struct


class UnsafeUpload(Exception):
    """The scanner rejected the file."""


class ScannerUnavailable(Exception):
    """A configured scanner did not return a definitive result."""


def scanner_exchange(command, body=b""):
    host = os.getenv("CLAMAV_HOST")
    if not host:
        return None
    try:
        with socket.create_connection((host, int(os.getenv("CLAMAV_PORT", "3310"))), timeout=3) as connection:
            connection.settimeout(15)
            connection.sendall(command)
            if body:
                view = memoryview(body)
                for start in range(0, len(view), 65_536):
                    block = view[start : start + 65_536]
                    connection.sendall(struct.pack("!I", len(block)))
                    connection.sendall(block)
                connection.sendall(b"\0\0\0\0")
            with connection.makefile("rb") as stream:
                response = stream.readline(1024).rstrip(b"\0\r\n")
            return response
    except (OSError, ValueError) as exc:
        raise ScannerUnavailable("Document scanner is unavailable") from exc


def scan(body):
    # Use the newline command protocol so the reply is newline-terminated as well.
    result = scanner_exchange(b"nINSTREAM\n", body)
    if result is None or result == b"stream: OK":
        return
    if result.endswith(b" FOUND"):
        raise UnsafeUpload("The document did not pass malware scanning")
    raise ScannerUnavailable("Document scanner did not return a clean verdict")


def scanner_ready():
    return scanner_exchange(b"nPING\n") in (None, b"PONG")
