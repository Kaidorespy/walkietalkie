# Walkie

![Status](https://img.shields.io/badge/status-100%25-brightgreen)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Local network chat + file drop. Zero config, zero cloud, zero friction.

## Quick Start

1. Run `walkie.exe` (or `python walkie.pyw`)
2. Anyone else on the same WiFi running walkie appears automatically
3. Type and send. Drop files. Done.

## Features

- **auto-discovery** - finds everyone on your network, no IP addresses needed
- **channels** - send to "all" or DM a specific person
- **file transfer** - drag files onto the drop zone, they appear in receiver's Downloads
- **custom handles** - click your name to change it, persists across sessions
- **markdown** - use `*italic*`, `**bold**`, `***both***`
- **always on top** - stays visible while you work

## Usage

| action | how |
|--------|-----|
| send message | type in bottom bar, hit enter |
| send file | drag onto drop zone (or click to browse) |
| change name | click "you: [name]" |
| DM someone | select their name in the "to:" dropdown |
| broadcast | set dropdown to "all" |

## Files

| location | what |
|----------|------|
| `walkie.exe` | main app (portable) |
| `Downloads\walkie\` | received files land here |
| `~/.walkie_config.json` | your handle + settings |

## Troubleshooting

### "I can't see the other person online"

**1. Set network to Private (most common fix)**
- Settings → Network & Internet → WiFi → click your network
- Set "Network profile" to **Private** (not Public)
- Do this on BOTH machines

**2. Add firewall rules**

Run these in PowerShell as admin on BOTH machines:
```powershell
New-NetFirewallRule -DisplayName "walkie-tcp" -Direction Inbound -LocalPort 52526 -Protocol TCP -Action Allow
New-NetFirewallRule -DisplayName "walkie-udp" -Direction Inbound -LocalPort 52525 -Protocol UDP -Action Allow
```

**3. Check for virtual adapters / VPNs**

Virtual network adapters can hijack broadcasts. Common culprits:
- **VirtualBox** - "VirtualBox Host-Only Network"
- **VMware** - "VMware Network Adapter"
- **Docker** - "vEthernet" adapters
- **Tailscale** - mesh VPN (disable or uninstall)
- **Hamachi** - gaming VPN
- **Any VPN software** - can route traffic wrong

To fix:
- Control Panel → Network and Sharing Center → Change adapter settings
- Right-click virtual adapters → **Disable**
- Or disconnect/exit VPN software from system tray
- Worst case: uninstall the VPN

This was our #1 sneaky issue - broadcasts were going to a virtual network instead of the real WiFi.

### "I can send but not receive" (one-way communication)

- Usually a firewall issue on the receiving end
- Run the firewall commands above on the machine that can't receive
- Make sure network is set to Private

### "Messages not showing in transcript"

- Restart walkie to clear peer cache
- If using multiple network adapters, disable virtual ones

### "Person keeps joining/leaving"

- Their walkie might be crashing - have them run from terminal to see errors:
  ```
  python walkie.pyw
  ```
- Check firewall rules on their machine

## Network Requirements

- Both machines on same WiFi network
- Same subnet (e.g., both `192.168.1.x`)
- Network set to Private
- Firewall allowing ports 52525 (UDP) and 52526 (TCP)
- No virtual network adapters interfering

## The Vision

No cloud. No accounts. No "share links". No upload limits. No waiting.

You're on the same network. The bits should just... go there.

Now they do.
