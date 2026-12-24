# nest-hub-claude-usage

Shows your Claude 5-hour and weekly limits on a Google Nest Hub.

![Dashboard with sample data](screenshot.png)

No rooting or custom firmware. A Windows PC serves a small web page and casts it to the Hub.

## How it works

- **Limits:** Claude Code passes your current limits to its [status line](https://code.claude.com/docs/en/statusline) command. `hub.py status` is that command, and saves them to `~/.claude/hub.json`.
- **Page:** `hub.py` serves the dashboard on port 8765.
- **Casting:** [catt](https://github.com/skorokithakis/catt) opens the page on the Hub. If the Hub stops asking for data for 90 seconds, it gets cast again.
- **Staying up:** the Hub closes a cast after about 10 minutes if nothing is playing, so the page loads a 1px image every 9 minutes. The idea comes from [ha-catt-fix](https://github.com/swiergot/ha-catt-fix).
- **Check-ins:** the limits only refresh when Claude Code gets a reply. A hidden Claude Code session sends a tiny Haiku message every 30 minutes, which also picks up usage from your phone, the web and other computers.

## Needs

- Windows 10 or 11, with the PC left on
- Python 3
- [Claude Code](https://code.claude.com/docs/en/setup), logged in to a paid Claude plan
- A Nest Hub on the same network as the PC

## Setup

Run these in PowerShell from the repo folder.

1. Find your Hub:
   ```powershell
   python -m pip install -r requirements.txt
   python -m catt.cli scan
   ```
2. Let the Hub reach the page. This one needs an **admin** PowerShell:
   ```powershell
   New-NetFirewallRule -DisplayName "Claude Hub" -Direction Inbound -Protocol TCP -LocalPort 8765 -RemoteAddress LocalSubnet -Action Allow
   ```
3. Run `claude` once in this folder, trust the folder, then exit.
4. Install:
   ```powershell
   powershell -ExecutionPolicy Bypass -File install.ps1 -Hub "Hub name or IP"
   ```

It starts straight away, and again at every login. Check-ins run from 7:00 to 23:30. Change that with `-From 9 -To 21`.

To stop it until the next login, run `stop.ps1`. To remove it, run `uninstall.ps1`. Both run the same way as `install.ps1`.

To see the page without a Hub, run `python hub.py` and open http://localhost:8765.

## Troubleshooting

| Problem | Try |
|---|---|
| `scan` finds nothing, or ping says "General failure" | Turn off your VPN, or turn on its "Allow LAN connections" setting |
| Hub is stuck on "DashCast force loading" | The Hub can't reach the PC. Check the firewall rule, and remove any inbound block rule for Python |
| "Waiting for Claude Code" | Send a message in Claude Code. The limits should appear under the input box |
| "Updated" time is old | The hidden Claude Code session isn't running. Run `claude` in this folder and look for a prompt it could be stuck on |

## Limitations

- It takes the screen back about two minutes after the page closes, even if you're watching something else on the Hub.
- Check-ins use a little of your limit and can start a 5-hour window when you aren't using Claude.
- The check-in task expires after 30 days. Logging in again makes a new one.
- Anyone on your network can open the page. It only shows usage numbers.

Not affiliated with Anthropic or Google.

## License

MIT
