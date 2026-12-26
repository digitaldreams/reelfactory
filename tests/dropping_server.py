"""Local servers that play a lost connection, for the adapters' tests (README 142).

Both are closed when the `with` block ends, also when the test fails. Nothing here sleeps: a
stalled answer waits for the end of the block, not for a clock.
"""

import contextlib
import socket
import struct
import threading
from collections.abc import Iterator

BIG_BODY_BYTES = 16_000_000  # far more than the two socket buffers hold, so the drop is certain


@contextlib.contextmanager
def a_server_that_resets_while_the_request_is_sent() -> Iterator[str]:
    """Yield a url whose server reads a little, then resets the connection.

    The server's receive buffer is small and the client's request is several MB, so the client
    is still sending when the reset comes: this is the drop urllib wraps in a URLError.
    """
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)

    def reset_the_first_connection() -> None:
        try:
            connection, _ = listener.accept()
        except OSError:
            return  # the listener was closed before anyone came
        connection.recv(1024)
        # Linger on with a zero time makes close() send a reset instead of a quiet goodbye.
        connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        connection.close()

    thread = threading.Thread(target=reset_the_first_connection, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{listener.getsockname()[1]}"
    finally:
        listener.close()
        thread.join(timeout=5)


@contextlib.contextmanager
def a_server_with_a_broken_answer(
    status: int,
    cut_off: bool,
    first_answer: bytes | None = None,
    requests_seen: list[bytes] | None = None,
) -> Iterator[str]:
    """Yield a url whose server sends an error status and headers, and a body that never ends.

    The headers promise 100 bytes and 5 come. Then the server either closes (`cut_off`) or
    stays silent until the block ends (a stall, past any short time out).
    With `first_answer`, the first request gets that body with status 200, so an adapter can be
    "used" before the trouble starts. `requests_seen` collects each request's first bytes.
    """
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(5)
    done = threading.Event()

    def answer_every_connection() -> None:
        nonlocal first_answer
        while True:
            try:
                connection, _ = listener.accept()
            except OSError:
                return
            with connection:
                request = connection.recv(65536)
                if requests_seen is not None:
                    requests_seen.append(request)
                if first_answer is not None:
                    head = f"HTTP/1.1 200 OK\r\nContent-Length: {len(first_answer)}\r\n\r\n"
                    connection.sendall(head.encode() + first_answer)
                    first_answer = None
                    continue
                connection.sendall(
                    f"HTTP/1.1 {status} Trouble\r\nContent-Length: 100\r\n\r\nshort".encode()
                )
                if not cut_off:
                    done.wait(timeout=10)

    thread = threading.Thread(target=answer_every_connection, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{listener.getsockname()[1]}"
    finally:
        done.set()
        listener.close()
        thread.join(timeout=5)


@contextlib.contextmanager
def a_server_that_does_not_speak_http(first_answer: bytes | None = None) -> Iterator[str]:
    """Yield a url whose server answers every request with text that is not HTTP.

    With `first_answer`, the first request gets that body with status 200 (to "use" an adapter).
    """
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(5)

    def answer_with_nonsense() -> None:
        nonlocal first_answer
        while True:
            try:
                connection, _ = listener.accept()
            except OSError:
                return
            with connection:
                connection.recv(65536)
                if first_answer is not None:
                    head = f"HTTP/1.1 200 OK\r\nContent-Length: {len(first_answer)}\r\n\r\n"
                    connection.sendall(head.encode() + first_answer)
                    first_answer = None
                    continue
                connection.sendall(b"this is not http\r\n\r\n")

    thread = threading.Thread(target=answer_with_nonsense, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{listener.getsockname()[1]}"
    finally:
        listener.close()
        thread.join(timeout=5)
