# Quick Start: run CS2 on stock Vercel Sandbox

The server runs inside Sandbox. Install Steam and Counter-Strike 2 only on the machine that will join. Use a Vercel account with access to a paid Pro or Enterprise project and a Steam account eligible to create a [Game Server Login Token](https://steamcommunity.com/dev/managegameservers) for app `730` (Counter-Strike 2).

**Use a game-server token for remote joins.** An anonymous server can start a map, authenticate with Steam, and reach Valve's relays while still reporting that connections are restricted to LAN. Those startup checks do not prove a remote player can join. Keep the token in a private local file; never commit it, paste it into chat, put it in a Vercel CLI argument, or publish raw logs that might contain it.

## 1. Prepare the Sandbox

Choose your Vercel team and project, then run these commands with the Vercel CLI:

```bash
scope=(--scope YOUR_TEAM --project YOUR_PROJECT)
vercel drives get-or-create "${scope[@]}" cs2-steam --region iad1 --max-size 100GiB
vercel sandbox create "${scope[@]}" --name cs2-relay-test --region iad1 \
  --vcpus 2 --timeout 4h --mount cs2-steam:/mnt/cs2
```

Install the game entirely inside Sandbox. The first install is about 71 GB on disk. Wait for `Success! App '730' fully installed.`

```bash
vercel sandbox exec "${scope[@]}" --detach cs2-relay-test -- bash -c '
  set -euo pipefail
  sudo apt-get -qq update
  sudo env DEBIAN_FRONTEND=noninteractive apt-get -qq -y install lib32gcc-s1 lib32stdc++6
  mkdir -p "$HOME/steamcmd" /mnt/cs2/server
  curl -fsSL https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz |
    tar -xz -C "$HOME/steamcmd"
  cd "$HOME/steamcmd"
  ./steamcmd.sh +force_install_dir /mnt/cs2/server +login anonymous +app_update 730 +quit
  test -x /mnt/cs2/server/game/cs2.sh
  mkdir -p "$HOME/.steam/sdk64"
  ln -s "$HOME/steamcmd/linux64/steamclient.so" "$HOME/.steam/sdk64/steamclient.so"
'
```

The detached install returns a command ID. Pass it to `vercel sandbox commands logs "${scope[@]}" cs2-relay-test INSTALL_COMMAND_ID` to watch the install. Anonymous SteamCMD **download** is separate from the authenticated **game-server** login.

## 2. Configure and start CS2

Follow [5Stack's relay settings](https://docs.5stack.gg/servers/steam-relay) in `/mnt/cs2/server/game/csgo/gameinfo_branchspecific.gi`. Preserve Valve's existing entries. Create `/mnt/cs2/server/game/csgo/cfg/relay_test.cfg` inside the Sandbox with file mode `600`, `sv_lan 0`, and a randomly generated `sv_password` for the join test. Do not put the Steam login token in that file. Before restarting an existing server, make sure its process is stopped and no process still owns UDP port `27015` in the Sandbox.

From a Bash or Zsh shell, set `token_file` to the path of the private file containing the Steam token on a single line. This sends the token through standard input and filters startup output inside the Sandbox:

```bash
token_file=/path/to/private-token-file
launcher=$(vercel sandbox exec "${scope[@]}" --detach --stdin cs2-relay-test -- bash -c '
  set -euo pipefail
  IFS= read -r -t 120 game_token
  [[ "$game_token" =~ ^[[:xdigit:]]{32}$ ]]
  cd /mnt/cs2/server/game
  stdbuf -oL -eL ./cs2.sh -dedicated -console +sv_setsteamaccount "$game_token" \
    +game_type 0 +game_mode 1 +map de_dust2 +exec relay_test.cfg </dev/null 2>&1 |
    sed -uE "/token|sv_setsteamaccount|sv_password|[[:xdigit:]]{32}/Id"
')
LC_ALL=C awk 'NR == 1 { sub(/\r$/, ""); print }' "$token_file" |
  vercel sandbox commands write "${scope[@]}" cs2-relay-test "$launcher"
vercel sandbox commands logs "${scope[@]}" cs2-relay-test "$launcher"
```

Check for an active map, successful Steam authentication, and `avail=OK` in the relay status. Then use the server Steam ID in the [player join instructions](join-test.md). Only a real join from another machine verifies remote play. Stop the Sandbox when done; the Drive preserves the game files for the next session.
