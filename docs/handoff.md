# CS2 relay handoff: Windows joined through Steam Datagram Relay

The Windows client joined Dust II with the full numeric Steam ID. The server logged `P2P SDR` and `SIGNONSTATE_FULL` at about 06:33 UTC on December 16, 2026. The remaining tests cover password enforcement and performance during play.

Keep the dedicated server on stock Vercel Sandbox. Run the Steam and Counter-Strike 2 (CS2) clients only on the Windows PC. The test uses Steam Datagram Relay (SDR), the Valve network that carries game traffic. Players use a Steam ID, not a public Sandbox port, a separate relay, or a VPN.

## Find the running server

The Vercel team is `Jack's projects` (Pro). Its CLI name is `jacks-projects-886b90d6`. On the other admin computer, sign in with `vercel login` if needed. Run the following commands in one Bash or Zsh terminal with the Vercel CLI (tested with `68.6.0`):

```bash
scope=(--scope jacks-projects-886b90d6 --project vercel-sandbox-default-project)
vercel whoami
vercel sandbox list --all "${scope[@]}" --name-prefix cs2-relay-test
vercel sandbox sessions list "${scope[@]}" cs2-relay-test
```

At 06:22 UTC on December 16, 2026 (10:22 p.m. PST on December 15), the server answered a local game query.

| Resource | State at handoff |
| --- | --- |
| Sandbox | `cs2-relay-test` in Northern Virginia (`iad1`), 2 vCPUs, 4,096 MB of memory, no published ports |
| Persistent Drive | `cs2-steam`, 100 GiB, mounted read-write at `/mnt/cs2`. The game directory is `/mnt/cs2/server/game`. |
| Running session | `sbx_czoQhwYjwCM1ckT39RJhvMspHZln`. Expected expiry: about 08:16 UTC on December 16 (12:16 a.m. PST). |
| Game | Dust II (`de_dust2`), version `1.42.0.1`, registered Steam ID `85568392937163824` |

If the running session ID matches the table, follow the server log in a private terminal. Press Ctrl+C to leave the log stream. The server keeps running without either admin computer.

```bash
launcher=cmd_50f844cf97bb4343a162e20c22e0
vercel sandbox commands get "${scope[@]}" cs2-relay-test "$launcher"
vercel sandbox commands logs "${scope[@]}" cs2-relay-test "$launcher"
```

- If CS2 is running, [get the live join command and password](join-test.md#get-the-join-command). Do not restart it. You do not need the Steam login token for this step.
- If the session is near expiry, see [Manage the test window](quick-start.md#3-manage-the-test-window). The default session lasts four hours.
- If CS2 stopped, follow [Start CS2](quick-start.md#start-cs2) with the `scope` above. This also resumes a stopped Sandbox. Keep the command ID that this launch prints. The previous ID does not work in another session.

The Drive keeps the game files and the player password across sessions. Do not repeat the installation. A restart needs the same [Steam Game Server Login Token](https://steamcommunity.com/dev/managegameservers) for app `730`. Supply it from a private file on the admin computer. Git does not transfer that file. Keep process arguments out of shared logs because they can contain the token.

Do not use `/mnt/cs2/launch-relay-test.sh`. It starts an anonymous server, which reported `Connections will be restricted to LAN only.`

## Capture a join attempt

1. Use the other computer's working SSH connection to the Windows PC. Make sure that you can access the Windows client files.
2. Start the server log stream. Record the time in UTC. Follow the [Windows join steps](join-test.md#join-and-report-the-result) with the current address and the separate join password.
3. Save the CS2 console output to `%TEMP%\cs2-join.txt` after each attempt. CS2 does not update this file automatically.
4. Compare the client and server events at that time. Keep the first network error, reason code, and any relay route or timeout messages. Remove credentials, player IDs, and personal addresses before sharing excerpts. Keep raw logs out of Git.

The successful Windows test used these developer console commands:

```text
password "YOUR_JOIN_PASSWORD"
connect "[85568392937163824]:0"
```

Use the player password (`sv_password`), never the server login token. The [host instructions](join-test.md#get-the-join-command) read the password from the private file `csgo/cfg/relay_test.cfg` in the game directory.

## What the evidence means

- Steam accepted the server login. The log showed `AuthStatus` as `OK`, `avail=OK config=OK anyrelay=OK` for SDR, and `ss_active` for the map. Ten local UDP queries succeeded. None tested the route from Windows.
- With `[G:1:17124400]:0`, the client targeted `85568397232131120` (instance `1`). The server authenticated as `85568392937163824` (instance `0`). The client reported `5003: Timed out attempting to connect`. The server logged no matching request.
- With the full numeric ID, the server accepted the connection on virtual port `0`. Steam selected `iad#167` as primary (estimated 70 ms) and `ord#379` as backup (71 ms). The empty `P2P_TURN_ServerList` warning also appeared during the successful join.
- The server reported receive queue overflows during sign-on. The route estimates do not measure sustained gameplay latency or packet loss.
- The server loaded the password file, but local replies reported no password requirement. [Test results and relay configuration](feasibility.md#server-test-on-december-16-utc) explain why password enforcement remains unknown.
- If the server records no matching attempt, inspect the client relay and Steam ID messages first. If the server rejects the attempt, use its exact reason before changing the configuration. After a successful join, test password enforcement and record the route, ping, packet loss, and disconnects.

## Why we switched admin computers

The Windows PC was `alpha` (`192.168.1.219`), account `alpha\scubbo`. From the first Mac, TCP connections to ports `22` and `2222` opened without an SSH greeting. Windows IP Helper owned the IPv4 listener on `2222`. A Windows rule forwarded `0.0.0.0:2222` to `172.22.148.85:2222`. A local SSH test also failed before login.

We did not change the forwarding rules or install a key. Use the known working SSH connection instead. SSH is for log collection only. The game does not use it.
