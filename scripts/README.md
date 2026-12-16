# Scripts

Run these Bash scripts from the repository root on your local computer. Each script calls the Vercel CLI (`vercel`) to manage the remote Sandbox.

## Overview

All four scripts accept `--team` (alias `--scope`), `--project`, and `--sandbox`. You can export `VERCEL_TEAM`, `VERCEL_PROJECT`, and `SANDBOX_NAME` instead of passing those flags on every command. Run any script with `--help` to print its full usage text.

If your global `vercel` CLI is older than `68.6.0`, update it with `npm i -g vercel@latest`. You can also override the CLI command per run by setting `VERCEL_BIN="npx --yes vercel@latest"`.

| Script | Purpose |
| --- | --- |
| `scripts/setup-sandbox.sh` | Create the persistent Drive and Sandbox |
| `scripts/install-cs2.sh` | Install SteamCMD, download or update CS2, and enable Steam Datagram Relay |
| `scripts/start-server.sh` | Start or restart the authenticated CS2 server |
| `scripts/connection-info.sh` | Query the running server and print the CS2 console join commands |

## `setup-sandbox.sh`

`setup-sandbox.sh` creates or retrieves a persistent Vercel Drive and creates a Sandbox that mounts that Drive at `/mnt/cs2`. It takes `--team` and `--project` as required inputs. The default configuration uses a `100GiB` Drive named `cs2-steam`, a Sandbox named `cs2-relay-test`, region `iad1`, `2` vCPUs, and a `4h` session timeout.

Optional flags let you override the defaults:

- `--sandbox <name>`: Sandbox name (default `cs2-relay-test`)
- `--drive <name>`: Persistent Drive name (default `cs2-steam`)
- `--drive-size <size>`: Persistent Drive maximum size (default `100GiB`)
- `--region <region>`: Vercel region for both Drive and Sandbox (default `iad1`)
- `--vcpus <count>`: Sandbox vCPU count (default `2`)
- `--timeout <duration>`: Sandbox session duration (default `4h`)

A `100GiB` Drive requires a paid Vercel Pro or Enterprise team. Run this script once per Sandbox.

## `install-cs2.sh`

`install-cs2.sh` installs the 32-bit runtime libraries (`lib32gcc-s1` and `lib32stdc++6`), downloads SteamCMD, and installs CS2 (app `730`) onto `/mnt/cs2/server`. It links `steamclient.so` into `$HOME/.steam/sdk64/` so the server can log in to Steam. After SteamCMD exits with code `0`, the script adds the two Steam Datagram Relay entries to `/mnt/cs2/server/game/csgo/gameinfo_branchspecific.gi` without removing Valve's existing entries.

The first download is about 71 GB and runs as a detached Sandbox command. If your terminal loses the log stream during the download, run the `vercel sandbox commands logs` command printed in the error output to reattach. Run `install-cs2.sh` again after a CS2 game update, because SteamCMD updates can overwrite `gameinfo_branchspecific.gi`.

## `start-server.sh`

`start-server.sh` starts the dedicated CS2 server inside the Sandbox. If the Sandbox is stopped, this script resumes it automatically. If CS2 is already running, the script stops the existing CS2 process before starting a new one.

Pass your private Steam Game Server Login Token file with `--token-file <path>` (or set `STEAM_TOKEN_FILE`). The script validates the 32-character hexadecimal token locally and sends it over standard input through `vercel sandbox commands write`. The token never appears in Vercel CLI arguments or streamed logs.

On the first launch, the script creates `/mnt/cs2/server/game/csgo/cfg/relay_test.cfg` with mode `600`, `sv_lan 0`, and a random 24-character join password (`sv_password`). Later restarts reuse that password file.

Optional flags:

- `--map <map>`: Starting map (default `de_dust2`)
- `--game-type <number>`: CS2 `game_type` value (default `0`)
- `--game-mode <number>`: CS2 `game_mode` value (default `1`)
- `--no-follow`: Print the launcher command ID and exit instead of streaming logs

## `connection-info.sh`

`connection-info.sh` queries the running CS2 server on `127.0.0.1:27015` inside the Sandbox and prints the map, game version, and join commands. By default, it also reads `sv_password` from `/mnt/cs2/server/game/csgo/cfg/relay_test.cfg` and prints both `password` and `connect`. Pass `--no-password` to omit the password line when you share your screen or run a demo.

The `connect` command uses the server's full 64-bit numeric Steam ID (for example `connect "[85568392920000000]:0"`). The short `[G:...]` form omits the server instance bits, which causes the CS2 client to target instance `1` instead of instance `0` and time out.

## Internal helpers

The `scripts/lib/` directory holds helper files used by the four scripts:

- `scripts/lib/common.sh`: Shared flag parsing, Vercel CLI version check, and Steam token validation
- `scripts/lib/configure_relay.py`: Updates `gameinfo_branchspecific.gi` with `net_p2p_listen_dedicated` and `CreateListenSocketP2P`
- `scripts/lib/query_server.py`: Sends a local Source Engine UDP query inside the Sandbox and formats the `connect` command
- `scripts/lib/parse_password.py`: Extracts `sv_password` from `relay_test.cfg`

To run the local unit tests for the helpers and script CLI checks, run:

```bash
python3 -m unittest discover -s tests -v
```
