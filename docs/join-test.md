# Join the CS2 relay test from Windows

## Before joining

Ask the host for the join password and the `connect` command. You need Steam and Counter-Strike 2 (CS2), not the Vercel CLI, a VPN, or the Steam server login token. If you also host the test, [get the join command](#get-the-join-command) from your admin terminal.

## Join and report the result

1. Open the latest version of CS2 in Steam.
2. In Settings → Game, set “Enable Developer Console” to “Yes”.
3. Press the backtick key to open the console.
4. Enter `password "YOUR_JOIN_PASSWORD"` with the join password from the host.
5. Paste the host's `connect` command with the full numeric Steam ID, brackets, and `:0`. Do not use the Sandbox URL.

Enter the password even if Steam shows no lock icon. [CS2 issue #3993](https://github.com/ValveSoftware/csgo-osx-linux/issues/3993) describes servers that require a password but do not advertise it.

If Dust II loads, play a round and report the ping and any stalls. If the join fails, report the exact error and time. Omit the password from logs and screenshots.

## Get the join command

Host only: use the Bash or Zsh terminal from the [Quick Start](quick-start.md#1-prepare-the-sandbox). If the Sandbox stopped, [start CS2](quick-start.md#start-cs2) first. This block asks the running game for its map, version, and Steam ID without restarting it.

```bash
vercel sandbox exec "${scope[@]}" --stdin cs2-relay-test -- python3 - <<'PY'
import socket
import struct

# Ask the server on its local UDP port. Some servers request a second packet.
header = b'\xff' * 4
query = header + b'TSource Engine Query\0'
try:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(4)
        sock.connect(('127.0.0.1', 27015))
        sock.send(query)
        reply = sock.recv(4096)
        if reply.startswith(header + b'A'):
            sock.send(query + reply[5:9])
            reply = sock.recv(4096)
except (ConnectionRefusedError, socket.timeout):
    raise SystemExit('No CS2 reply. Wait for ss_active or inspect the server logs.')

if not reply.startswith(header + b'I'):
    raise SystemExit('No server information. Inspect the launch logs.')
_, map_name, _, _, fields = reply[6:].split(b'\0', 4)
version, extra = fields[9:].split(b'\0', 1)
print('Map:', map_name.decode(), 'Version:', version.decode())

# The optional port comes before the Steam ID in the server reply.
if not extra or not extra[0] & 0x10:
    raise SystemExit('No Steam ID yet. Wait for Steam login.')
offset = 3 if extra[0] & 0x80 else 1
steam_id, = struct.unpack_from('<Q', extra, offset)
if (steam_id >> 52) & 15 != 3:
    raise SystemExit('Not a registered game server. Check the Steam login token.')
print(f'connect "[{steam_id}]:0"')
PY
```

Read the join password (`sv_password`) in private. Share only the password and the `connect` line with the player.

```bash
vercel sandbox read "${scope[@]}" cs2-relay-test /mnt/cs2/server/game/csgo/cfg/relay_test.cfg
```

The full 64-bit Steam ID includes the server instance. The short `[G:…]` form omits it. During testing, CS2 defaulted the short form to instance `1` while the server registered on instance `0`, which caused connections to time out.

A local reply does not prove a remote join works. After the test, [stop the Sandbox](quick-start.md#3-manage-the-test-window).
