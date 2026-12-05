# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Count spurious EINTR of blocking syscalls with a timeout (RC-SIM ballast check D5).

20 `epoll_wait` and 20 receive-with-timeout calls of 50 ms on idle descriptors, through libc
(Python's own wrappers retry on EINTR and would hide it). Exit 1 if any call got EINTR.
"""

import ctypes
import errno
import json
import select
import socket
import struct
import sys

libc = ctypes.CDLL(None, use_errno=True)


def count(call) -> int:
    n = 0
    for _ in range(20):
        ctypes.set_errno(0)
        if call() < 0 and ctypes.get_errno() == errno.EINTR:
            n += 1
    return n


def main() -> int:
    ep = select.epoll()
    a, _b = socket.socketpair()
    a.setsockopt(socket.SOL_SOCKET, socket.SO_RCVTIMEO, struct.pack("ll", 0, 50_000))
    event, byte = ctypes.create_string_buffer(16), ctypes.create_string_buffer(1)
    res = {
        "calls_each": 20,
        "epoll_wait_eintr": count(lambda: libc.epoll_wait(ep.fileno(), event, 1, 50)),
        "recv_eintr": count(lambda: libc.recv(a.fileno(), byte, 1, 0)),
    }
    print(json.dumps(res))
    return int(res["epoll_wait_eintr"] + res["recv_eintr"] > 0)


if __name__ == "__main__":
    sys.exit(main())
