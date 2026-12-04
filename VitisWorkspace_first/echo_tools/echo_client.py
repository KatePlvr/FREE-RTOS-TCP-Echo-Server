"""TCP echo client. Python 3 standard library only; no packages required."""

import argparse
import socket
import sys
import time


def receive_exact(sock, count):
    result = bytearray()
    while len(result) < count:
        part = sock.recv(min(65536, count - len(result)))
        if not part:
            raise ConnectionError("Server closed before returning all bytes")
        result.extend(part)
    return bytes(result)


def check_echo(host, port, payload, timeout=5.0, chunk_size=4096):
    """Interleave send/receive to avoid filling both TCP windows on large files."""
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        started = time.perf_counter()
        for offset in range(0, len(payload), chunk_size):
            block = payload[offset:offset + chunk_size]
            sock.sendall(block)
            returned = receive_exact(sock, len(block))
            if returned != block:
                raise ValueError("Echo mismatch in block at byte {}".format(offset))
        # A half-close must still allow the server to finish sending its response.
        sock.shutdown(socket.SHUT_WR)
        if sock.recv(1):
            raise ValueError("Server returned extra bytes")
        return time.perf_counter() - started


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="Board IPv4 address")
    parser.add_argument("--port", type=int, default=7)
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--repeat", type=int, default=1,
                        help="Open a new TCP connection for every repetition")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--message", default=None, help="UTF-8 text")
    source.add_argument("--file", help="Send a binary file")
    source.add_argument("--test", action="store_true", help="Binary/reconnect checks")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.repeat < 1 or args.timeout <= 0:
        parser.error("port must be 1..65535, repeat >= 1 and timeout > 0")

    try:
        if args.test:
            cases = [b"", b"a", b"Hi", b"quit", b"\x00\xff\x00\x80",
                     bytes(range(256)) * 257]
            repetitions = max(12, args.repeat)
        else:
            if args.file:
                with open(args.file, "rb") as stream:
                    payload = stream.read()
            else:
                payload = (args.message if args.message is not None
                           else "Hello Eclypse Z7!").encode("utf-8")
            cases, repetitions = [payload], args.repeat
        for repetition in range(repetitions):
            for payload in cases:
                elapsed = check_echo(args.host, args.port, payload, args.timeout)
                print("PASS connection {}: {} bytes, {:.3f} s".format(
                    repetition + 1, len(payload), elapsed))
        print("All sent bytes were echoed correctly.")
        return 0
    except (OSError, ValueError) as error:
        print("FAIL: {}".format(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
