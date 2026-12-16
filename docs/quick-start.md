# Quick Start: run CS2 on stock Vercel Sandbox

Run these commands in one Bash or Zsh terminal with the Vercel CLI. The Sandbox runs the Counter-Strike 2 (CS2) server. If you only want to play, use the [Windows join instructions](join-test.md).

Use a paid Pro or Enterprise project. Create a [Steam Game Server Login Token](https://steamcommunity.com/dev/managegameservers) for CS2 (app `730`). Save it on one line in a private file outside the repo. Do not share the token, commit it, pass it as a Vercel CLI argument, or publish raw logs. Players need only the separate join password and the server address.

## 1. Prepare the Sandbox

Replace `YOUR_TEAM` and `YOUR_PROJECT` with your Vercel team and project. Keep this selection (`scope`) for all the commands below.

```bash
scope=(--scope YOUR_TEAM --project YOUR_PROJECT)
vercel sandbox list --all "${scope[@]}" --name-prefix cs2-relay-test
```

If the server is running, [get the join command](join-test.md#get-the-join-command) without restarting it. If the installed Sandbox stopped, [start CS2](#start-cs2) without another download. For a first install, create the Drive and Sandbox:

```bash
vercel drives get-or-create "${scope[@]}" cs2-steam --region iad1 --max-size 100GiB
vercel sandbox create "${scope[@]}" --name cs2-relay-test --region iad1 \
  --vcpus 2 --timeout 4h --mount cs2-steam:/mnt/cs2
```

The first install uses about 71 GB on the Drive. SteamCMD downloads the files anonymously. The server uses your token in step 2 because anonymous servers report a local network restriction.

```bash
installer=$(vercel sandbox exec "${scope[@]}" --detach cs2-relay-test -- bash -c '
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
  if [[ ! -e "$HOME/.steam/sdk64/steamclient.so" ]]; then
    ln -s "$HOME/steamcmd/linux64/steamclient.so" "$HOME/.steam/sdk64/steamclient.so"
  fi
  test -r "$HOME/.steam/sdk64/steamclient.so"
')
printf 'Installer ID: %s\n' "$installer"
vercel sandbox commands logs "${scope[@]}" cs2-relay-test "$installer"
vercel sandbox commands get "${scope[@]}" cs2-relay-test "$installer"
```

Wait for `Success! App '730' fully installed.` and `exited (0)`. If the log stream disconnects, repeat the last two commands, not the installation.

## 2. Configure and start CS2

Run this block after installation or a SteamCMD update. It applies [5Stack's two Steam relay settings](https://docs.5stack.gg/servers/steam-relay) without replacing Valve's other entries.

```bash
vercel sandbox exec "${scope[@]}" --workdir /mnt/cs2/server/game/csgo \
  --stdin cs2-relay-test -- python3 - <<'PY'
import re
from pathlib import Path

info = Path('gameinfo_branchspecific.gi')
original = text = info.read_text()
# A stock installation has ConVars but can omit NetworkSystem.
if 'NetworkSystem' not in text:
    head, end, tail = text.rpartition('}')
    if not end or tail.strip():
        raise SystemExit('Unexpected GameInfo layout. No changes made.')
    text = head + '\tNetworkSystem\n\t{\n\t}\n' + end + tail

for block, key, value in [
    ('ConVars', 'net_p2p_listen_dedicated', '1'),
    ('NetworkSystem', 'CreateListenSocketP2P', '2'),
]:
    sections = list(re.finditer(rf'(?m)^[ \t]*"?{block}"?\s*\{{([^{{}}]*)\}}', text))
    if len(sections) != 1:
        raise SystemExit(f'Unexpected {block} layout. No changes made.')
    section = sections[0]
    if key in text:
        if not re.search(rf'(?m)^\s*"?{key}"?\s+"?{value}"?\s*$', section[1]):
            raise SystemExit(f'Conflicting {key}. No changes made.')
        continue
    pos = section.start(1)
    text = text[:pos] + f'\n\t\t"{key}" "{value}"' + text[pos:]

if text != original:
    info.write_text(text)
print('Relay settings ready.')
PY
```

Wait for `Relay settings ready.` before the first start.

### Start CS2

Set `token_file` to the path of your private Steam token file. This command resumes a stopped Sandbox. If CS2 is running, this block restarts it and disconnects players.

```bash
token_file=/path/to/private-token-file
launcher=$(vercel sandbox exec "${scope[@]}" --detach --stdin cs2-relay-test -- bash -c '
  set -euo pipefail
  # Read the Steam login token from standard input, not from the join configuration.
  IFS= read -r -t 120 game_token
  [[ "$game_token" =~ ^[[:xdigit:]]{32}$ ]]
  cd /mnt/cs2/server/game

  # The game can outlive its launcher. Stop only this copy of CS2.
  for pid in $(pgrep -x cs2); do
    [[ /proc/$pid/exe -ef bin/linuxsteamrt64/cs2 ]] || continue
    kill -TERM "$pid"
    timeout 15s tail --pid="$pid" -f /dev/null || {
      echo "CS2 did not stop within 15 seconds." >&2
      exit 1
    }
  done

  # Leave other services alone if one still holds the game port.
  sockets=$(ss -H -aun "sport = :27015")
  if [[ -n "$sockets" ]]; then
    echo "UDP port 27015 is busy. CS2 did not start." >&2
    exit 1
  fi

  # Generate a private join password once. Keep it across restarts.
  cfg=csgo/cfg/relay_test.cfg
  if [[ -s "$cfg" ]]; then
    chmod 600 "$cfg"
  else
    join_password=$(openssl rand -hex 12)
    install -m 600 /dev/null "$cfg"
    printf "sv_lan 0\nsv_password \"%s\"\n" "$join_password" > "$cfg"
  fi

  # Filter credentials out of the startup logs.
  stdbuf -oL -eL ./cs2.sh -dedicated -console +sv_setsteamaccount "$game_token" \
    +game_type 0 +game_mode 1 +map de_dust2 +exec relay_test.cfg </dev/null 2>&1 |
    sed -uE "/token|sv_setsteamaccount|sv_password|[[:xdigit:]]{32}/Id"
')
LC_ALL=C awk 'NR == 1 { sub(/\r$/, ""); print }' "$token_file" |
  vercel sandbox commands write "${scope[@]}" cs2-relay-test "$launcher"
printf 'Server command ID: %s\n' "$launcher"
vercel sandbox commands logs "${scope[@]}" cs2-relay-test "$launcher"
```

Wait for Steam authentication (`AuthStatus ... OK`), the relay (`avail=OK`), and the map (`ss_active`). Press Ctrl+C to leave the log stream without stopping CS2. [Get the join command](join-test.md#get-the-join-command) for the Windows player.

## 3. Manage the test window

The four-hour timer starts when the Sandbox starts, not when the game loads. Closing the laptop does not stop the download or server. To add an hour before the session expires:

```bash
vercel sandbox extend "${scope[@]}" cs2-relay-test 1h
```

To stop the server after the test:

```bash
vercel sandbox stop "${scope[@]}" cs2-relay-test
```

The Drive keeps the game files and join password. [Storage charges](https://vercel.com/docs/drives/pricing) continue while the Sandbox is stopped. A session restart does not restore a match.
