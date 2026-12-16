import importlib.util
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LIB_DIR = REPO_ROOT / "scripts" / "lib"

STOCK_GAMEINFO = """\
"GameInfo"
{
\tFileSystem
\t{
\t\tForceFixedAppIds\t1
\t\tSteamAppId\t\t\t730
\t\tBreakpadAppId\t\t\t2347771
\t\tBreakpadAppId_Tools\t\t2347779
\t}

\tPanorama
\t{
\t\t"PreprocessResources"\t  "1"
\t}

\tConVars
\t{
\t\t"cl_usesocketsforloopback" "0"
\t}
}
"""


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_a2s_info_reply(
    map_name: str,
    version: str,
    steam_id: int | None,
    include_port: bool = True,
) -> bytes:
    header = b"\xff\xff\xff\xffI\x11"
    body = (
        b"CS2 Server\0"
        + map_name.encode()
        + b"\0csgo\0Counter-Strike 2\0"
        + struct.pack("<H", 730)
        + b"\x00\x0a\x02dl\x00\x01"
        + version.encode()
        + b"\0"
    )
    edf = 0
    extra = bytearray()
    if include_port:
        edf |= 0x80
        extra.extend(struct.pack("<H", 27015))
    if steam_id is not None:
        edf |= 0x10
        extra.extend(struct.pack("<Q", steam_id))
    return header + body + bytes([edf]) + bytes(extra)


class ConfigureRelayTests(unittest.TestCase):
    def run_configure(self, content: str) -> tuple[subprocess.CompletedProcess[str], str]:
        script = LIB_DIR / "configure_relay.py"
        with tempfile.TemporaryDirectory() as tmp:
            gi_path = Path(tmp) / "gameinfo_branchspecific.gi"
            gi_path.write_text(content, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(script)],
                cwd=tmp,
                text=True,
                capture_output=True,
                check=False,
            )
            return result, gi_path.read_text(encoding="utf-8")

    def test_adds_relay_settings_to_stock_gameinfo(self):
        result, updated = self.run_configure(STOCK_GAMEINFO)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("Relay settings ready.", result.stdout)
        self.assertIn('"net_p2p_listen_dedicated" "1"', updated)
        self.assertIn("NetworkSystem", updated)
        self.assertIn('"CreateListenSocketP2P" "2"', updated)
        self.assertIn("SteamAppId\t\t\t730", updated)
        self.assertIn('"cl_usesocketsforloopback" "0"', updated)

    def test_is_idempotent_on_second_run(self):
        first, once = self.run_configure(STOCK_GAMEINFO)
        self.assertEqual(first.returncode, 0, msg=first.stderr)
        second, twice = self.run_configure(once)
        self.assertEqual(second.returncode, 0, msg=second.stderr)
        self.assertEqual(once, twice)

    def test_adds_setting_to_existing_empty_network_system_block(self):
        content = STOCK_GAMEINFO[:-2] + "\n\tNetworkSystem\n\t{\n\t}\n}\n"
        result, updated = self.run_configure(content)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(updated.count("NetworkSystem"), 1)
        self.assertIn('"CreateListenSocketP2P" "2"', updated)

    def test_rejects_conflicting_setting_without_modifying_file(self):
        conflicting = STOCK_GAMEINFO.replace(
            '"cl_usesocketsforloopback" "0"',
            '"net_p2p_listen_dedicated" "0"\n\t\t"cl_usesocketsforloopback" "0"',
        )
        result, after = self.run_configure(conflicting)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Conflicting net_p2p_listen_dedicated", result.stderr)
        self.assertEqual(after, conflicting)

    def test_rejects_missing_convars_block_without_modifying_file(self):
        broken = '"GameInfo"\n{\n\tFileSystem\n\t{\n\t\tSteamAppId 730\n\t}\n}\n'
        result, after = self.run_configure(broken)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unexpected ConVars layout", result.stderr)
        self.assertEqual(after, broken)


class QueryServerTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_module("query_server", LIB_DIR / "query_server.py")

    def test_parses_registered_server_with_port_and_formats_steamid64(self):
        registered_id = (1 << 56) | (3 << 52) | 17124400
        reply = build_a2s_info_reply("de_dust2", "1.42.0.1", registered_id, include_port=True)
        map_name, version, steam_id = self.mod.parse_info_reply(reply)
        self.assertEqual(map_name, "de_dust2")
        self.assertEqual(version, "1.42.0.1")
        self.assertEqual(steam_id, registered_id)
        self.assertEqual(
            self.mod.format_connect_command(steam_id),
            f'connect "[{registered_id}]:0"',
        )

    def test_parses_registered_server_without_optional_port(self):
        registered_id = (1 << 56) | (3 << 52) | 424242
        reply = build_a2s_info_reply("de_mirage", "1.42.0.1", registered_id, include_port=False)
        map_name, version, steam_id = self.mod.parse_info_reply(reply)
        self.assertEqual(map_name, "de_mirage")
        self.assertEqual(version, "1.42.0.1")
        self.assertEqual(steam_id, registered_id)

    def test_rejects_anonymous_game_server(self):
        anon_id = (1 << 56) | (4 << 52) | (99 << 32) | 123456
        reply = build_a2s_info_reply("de_dust2", "1.42.0.1", anon_id)
        with self.assertRaises(ValueError) as ctx:
            self.mod.parse_info_reply(reply)
        self.assertIn("Not a registered game server", str(ctx.exception))

    def test_rejects_reply_without_steam_id(self):
        reply = build_a2s_info_reply("de_dust2", "1.42.0.1", None)
        with self.assertRaises(ValueError) as ctx:
            self.mod.parse_info_reply(reply)
        self.assertIn("No Steam ID yet", str(ctx.exception))

    def test_queries_real_udp_socket_with_challenge_handshake(self):
        registered_id = (1 << 56) | (3 << 52) | 987654
        challenge = b"\x12\x34\x56\x78"
        info_reply = build_a2s_info_reply("de_inferno", "1.42.0.1", registered_id)

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
            server.bind(("127.0.0.1", 0))
            port = server.getsockname()[1]
            server.settimeout(2.0)

            def serve_once():
                pkt1, addr = server.recvfrom(4096)
                if pkt1 == b"\xff\xff\xff\xffTSource Engine Query\0":
                    server.sendto(b"\xff\xff\xff\xffA" + challenge, addr)
                pkt2, addr2 = server.recvfrom(4096)
                if pkt2 == b"\xff\xff\xff\xffTSource Engine Query\0" + challenge:
                    server.sendto(info_reply, addr2)

            thread = threading.Thread(target=serve_once, daemon=True)
            thread.start()
            map_name, version, steam_id = self.mod.query_local_server(
                host="127.0.0.1", port=port, timeout=1.5
            )
            thread.join(timeout=2.0)

        self.assertEqual(map_name, "de_inferno")
        self.assertEqual(version, "1.42.0.1")
        self.assertEqual(steam_id, registered_id)

    def test_timeout_against_unresponsive_udp_port(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as silent_sock:
            silent_sock.bind(("127.0.0.1", 0))
            port = silent_sock.getsockname()[1]
            with self.assertRaises(RuntimeError) as ctx:
                self.mod.query_local_server(host="127.0.0.1", port=port, timeout=0.1)
            self.assertIn("No CS2 reply", str(ctx.exception))


class ParsePasswordTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_module("parse_password", LIB_DIR / "parse_password.py")

    def test_extracts_quoted_password(self):
        cfg = 'sv_lan 0\nsv_password "deadbeef1234567890abcdef"\n'
        self.assertEqual(self.mod.extract_password(cfg), "deadbeef1234567890abcdef")

    def test_extracts_unquoted_password_and_ignores_comments(self):
        cfg = '// sv_password "wrong"\nsv_lan 0\n  sv_password   secret_pass  \n'
        self.assertEqual(self.mod.extract_password(cfg), "secret_pass")

    def test_rejects_missing_or_empty_password(self):
        with self.assertRaises(ValueError):
            self.mod.extract_password("sv_lan 0\n")
        with self.assertRaises(ValueError):
            self.mod.extract_password('sv_password ""\n')


if __name__ == "__main__":
    unittest.main()
