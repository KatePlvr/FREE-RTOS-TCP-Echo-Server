"""Host-side protocol checks; these do not substitute for a board test."""

import socket
import socketserver
import threading
import unittest

from echo_client import check_echo


class FragmentedEcho(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        while True:
            data = self.request.recv(4096)
            if not data:
                break
            # Deliberately split every received block across multiple sends.
            self.request.sendall(data[:1])
            self.request.sendall(data[1:3])
            if len(data) > 3:
                self.request.sendall(data[3:])


class CorruptEcho(socketserver.BaseRequestHandler):
    def handle(self):
        data = self.request.recv(4096)
        self.request.sendall(bytes(value ^ 0xff for value in data))


class TruncatedEcho(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.recv(4096)
        self.request.sendall(b"a")


class LocalServer:
    def __init__(self, handler):
        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        self.server.daemon_threads = True

    def __enter__(self):
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self.server.server_address

    def __exit__(self, *unused):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()


class EchoProtocolTests(unittest.TestCase):
    def test_fragmented_binary_and_large_payload(self):
        with LocalServer(FragmentedEcho) as (host, port):
            for payload in (b"", b"a", b"ab", b"quit", b"\x00\xff",
                            bytes(range(256)) * 257):
                check_echo(host, port, payload)

    def test_reconnect_more_than_eight_times(self):
        with LocalServer(FragmentedEcho) as (host, port):
            for number in range(12):
                check_echo(host, port, b"Reconnect " + bytes([number]))

    def test_corruption_is_detected(self):
        with LocalServer(CorruptEcho) as (host, port):
            with self.assertRaisesRegex(ValueError, "Echo mismatch"):
                check_echo(host, port, b"abc")

    def test_early_close_is_detected(self):
        with LocalServer(TruncatedEcho) as (host, port):
            with self.assertRaises(ConnectionError):
                check_echo(host, port, b"abc")


if __name__ == "__main__":
    unittest.main(verbosity=2)
