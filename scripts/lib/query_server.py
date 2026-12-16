#!/usr/bin/env python3
"""Query a local CS2 server over UDP and print its map, version, and connect command."""

import socket
import struct

PACKET_HEADER = b"\xff" * 4
INFO_QUERY = PACKET_HEADER + b"TSource Engine Query\0"


def parse_info_reply(reply: bytes) -> tuple[str, str, int]:
    if not reply.startswith(PACKET_HEADER + b"I"):
        raise ValueError("No server information. Check the CS2 server logs.")

    _, map_name, _, _, fields = reply[6:].split(b"\0", 4)
    version, extra = fields[9:].split(b"\0", 1)

    if not extra or not (extra[0] & 0x10):
        raise ValueError("No Steam ID yet. Wait for Steam login.")

    # The optional 2-byte port precedes the 8-byte Steam ID when flag 0x80 is set.
    offset = 3 if (extra[0] & 0x80) else 1
    if len(extra) < offset + 8:
        raise ValueError("Incomplete Steam ID in server reply.")

    (steam_id,) = struct.unpack_from("<Q", extra, offset)
    if ((steam_id >> 52) & 0xF) != 3:
        raise ValueError("Not a registered game server. Check the Steam login token.")

    return map_name.decode("utf-8", errors="replace"), version.decode("utf-8", errors="replace"), steam_id


def format_connect_command(steam_id: int) -> str:
    # Use the full 64-bit Steam ID so CS2 preserves the server's instance bits.
    return f'connect "[{steam_id}]:0"'


def query_local_server(host: str = "127.0.0.1", port: int = 27015, timeout: float = 4.0) -> tuple[str, str, int]:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            sock.connect((host, port))
            sock.send(INFO_QUERY)
            reply = sock.recv(4096)
            if reply.startswith(PACKET_HEADER + b"A"):
                sock.send(INFO_QUERY + reply[5:9])
                reply = sock.recv(4096)
    except (ConnectionRefusedError, TimeoutError, socket.timeout) as err:
        raise RuntimeError(
            "No CS2 reply on 127.0.0.1:27015. Wait for ss_active or check the server logs."
        ) from err

    return parse_info_reply(reply)


def main() -> None:
    try:
        map_name, version, steam_id = query_local_server()
    except (RuntimeError, ValueError) as err:
        raise SystemExit(str(err)) from err

    print(f"Map: {map_name}")
    print(f"Version: {version}")
    print(format_connect_command(steam_id))


if __name__ == "__main__":
    main()
