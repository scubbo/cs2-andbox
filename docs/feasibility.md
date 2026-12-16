# Counter-Strike 2 on stock Vercel Sandbox

Investigation dates: December 15–16, 2026. A Windows client joined Dust II on stock Vercel Sandbox through Steam Datagram Relay. Follow the [Quick Start](../QUICK_START.md) to deploy and join with the scripts in this repository.

## Recommended approach

Run the Linux Counter-Strike 2 (CS2) dedicated server in a stock Vercel Sandbox on `amd64` (64-bit x86). Use Steam Datagram Relay (SDR), Valve's network for relaying game traffic. Players join with the [full numeric Steam ID](join-test.md#get-the-join-command) in the unmodified CS2 client. This design needs no public Sandbox port, separate relay VM, or player VPN.

Vercel's [Daytona migration guide](https://vercel.com/kb/guide/migrate-from-daytona-to-vercel-sandbox) explicitly lists no Sandbox equivalent for raw TCP or UDP port forwarding. [Sandbox port URLs](https://vercel.com/docs/sandbox/examples/expose-a-port) serve HTTP and WebSocket traffic. Publishing the default CS2 gameplay port (`27015/udp`) as a Sandbox route would not let players join by IP and port. [Vercel Daemons](https://vercel.com/docs/daemons/migrate) accept no inbound traffic either and are out of scope. [Steam Support](https://help.steampowered.com/en/faqs/view/2EA8-4D75-DA21-31EB) distinguishes the UDP gameplay port from the TCP port for remote administration (RCON).

## What we verified

The first probes used disposable Sandboxes in `iad1` (Northern Virginia) with the default outbound policy and no published ports.

| Check | Result | What it establishes |
| --- | --- | --- |
| Outbound UDP | A Python UDP socket sent a STUN binding request to [Cloudflare's public STUN endpoint](https://developers.cloudflare.com/realtime/turn/) at `stun.cloudflare.com:3478`. A matching 32-byte success reply came back in 2.1 ms. Exit code: 0. | A Sandbox can initiate UDP traffic and receive replies on this path. The measurement is not player latency or evidence that Valve's endpoints are reachable. |
| Steam connectivity | Installed the 32-bit libraries `lib32gcc-s1` and `lib32stdc++6`, bootstrapped [Valve's SteamCMD installer](https://developer.valvesoftware.com/wiki/SteamCMD), and ran `./steamcmd.sh +login anonymous +quit`. It printed `Connecting anonymously to Steam Public...OK`. Exit code: 0. | SteamCMD can log into Steam anonymously to download files. The game server needs a separate login. |
| Valve relay configuration | An HTTPS request to [Valve's relay configuration endpoint for app 730](https://api.steampowered.com/ISteamApps/GetSDRConfig/v1/?appid=730) returned revision `1797368902`, with 220 relays globally and four in Sterling, Virginia. Exit code: 0. | Stock Sandbox can fetch the live CS2 relay configuration, and Valve advertises relays near `iad1`. This does not test UDP to those relays or identify the route a match would use. |
| CPU and disk | The UDP probe reported `x86_64`, the `sse4_2` and `popcnt` CPU features, and 60.5 GiB free on the stock filesystem. | The test host has the expected architecture and CPU features, but the built-in disk is too small for a standard CS2 install. |

## Server test on December 16 (UTC)

We ran the dedicated server with 2 vCPUs, 4 GB of memory, and no published ports. Its 100 GiB [Vercel Drive](https://vercel.com/docs/sandbox/concepts/drives) was in the same region as the Sandbox. [Drive limits](https://vercel.com/docs/drives/pricing) allow this size on paid Pro and Enterprise, not Hobby or a Pro trial.

| Test | Result |
| --- | --- |
| Install | SteamCMD installed [CS2 build `27215354`](https://steamdb.info/app/730/depots/) and exited `0`. The Drive reported 67 GiB used and 27 GiB available. |
| Steam login | The anonymous server loaded Dust II but warned that connections were restricted to LAN. With a game server login token, Steam assigned a persistent server ID. Authentication and relay status both reported `OK`. |
| Session timeout | After the four-hour session expired, the same Sandbox resumed with the game, relay settings, and private join file intact. Relaunching with the same token restored the same Steam ID without another download. |
| Version | [Valve's version check](https://partner.steamgames.com/doc/webapi/ISteamApps#UpToDateCheck) reported server version `2000952` (patch `1.42.0.1`) up to date. |
| Live game | All 10 UDP queries inside the Sandbox returned Dust II, app `730`, and the registered Steam ID. The [join command lookup](join-test.md#get-the-join-command) matched the startup log. These queries did not travel through the relay. |
| Password | The server loaded the private configuration, but all 10 replies reported a password flag of `0`. [CS2 issue #3993](https://github.com/ValveSoftware/csgo-osx-linux/issues/3993) describes this discrepancy. The flag cannot tell us whether the server enforces the password. |

## How the relay works

[Valve's documentation](https://partner.steamgames.com/doc/features/multiplayer/steamdatagramrelay) describes a peer-to-peer relay path that uses a Steam identity, distinct from Valve's hosted dedicated-server mode that expects public UDP ingress. [5Stack's CS2 guide](https://docs.5stack.gg/servers/steam-relay) documents the peer-to-peer settings for the shipped server. In `game/csgo/gameinfo_branchspecific.gi`, the game-specific configuration file, preserve the existing contents and set:

- `"net_p2p_listen_dedicated" "1"` in `ConVars` to turn on the peer-to-peer listener.
- `"CreateListenSocketP2P" "2"` in `NetworkSystem` to enable the relay listener.

A [Steam community report](https://steamcommunity.com/discussions/forum/14/4333106230734291832/?ctp=2) describes joining with inbound ports closed. The client uses the `connect` console command with the server's Steam ID and `:0` for the gameplay virtual port, for example `connect "[A:1:123456789:12345]:0"`. This is evidence for console joins, not for community server browser discovery. SteamCMD updates may replace the game config; check both settings after an update.

## First end-to-end test

Use the [Quick Start](quick-start.md) for authenticated startup. [Sandbox session limits](https://vercel.com/docs/sandbox/pricing) are 45 minutes on Hobby and 24 hours on Pro or Enterprise. A live match does not survive a stop and resume.

- [x] Install CS2, authenticate, and load Dust II with Steam relay access.
- [x] Resume the Sandbox and compare the game files and server identity.
- [x] [Join from Windows](join-test.md) through Steam with no VPN or published Sandbox port.
- [ ] Confirm that the server requires the join password. The local status reply is inconclusive.
- [ ] Play a few rounds and record the route, latency, packet loss, and any disconnects.

If Steam relay joins fail, capture the server and client logs before changing the setup. If a normal `IP:port` join becomes a requirement, candidates are a [managed public UDP tunnel](https://playit.gg/docs) or a public host running a [reverse UDP tunnel over WebSocket](https://wstunnel.erebe.dev/docs.html). Both add an external relay; the WebSocket option can stall delivery while TCP retransmits lost data. Neither fallback was tested. A private VPN would require players to join that network, so it is not the preferred path.
