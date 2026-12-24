# Claude Hub

A Claude Code style dashboard for the Google Nest Hub. See your Claude limits, your PC and your GitHub from across the room.

![Usage screen: session and weekly limits as bars](screenshot-usage.png)

| PC | GitHub |
|---|---|
| ![PC screen: CPU, memory, disk, Wi-Fi and GPU graphs](screenshot-pc.png) | ![GitHub screen: heatmap, streaks and commits](screenshot-github.png) |

*Screenshots use sample data.*

- **Usage:** your 5-hour session and weekly limits, and when they reset
- **PC:** CPU, memory, disk C:, Wi-Fi and GPU, with live 60-second graphs
- **GitHub:** contribution heatmap, streaks and latest public commits (optional)
- **Voice (optional):** say "Hey Claude" near the PC, and the answer is shown and spoken on the Hub. See [Voice](#voice)

Swipe between screens, or tap a tab. It stays where you leave it.

No rooting or custom firmware. A Windows PC serves a small web page and casts it to the Hub.

## How it works

- **Limits:** Claude Code passes your current limits to its [status line](https://code.claude.com/docs/en/statusline) command. `hub.py status` is that command, and saves them to `~/.claude/hub.json`.
- **Page:** `hub.py` serves the dashboard on port 8765.
- **PC stats:** `pc.py` reads the same Windows counters as Task Manager once a second, only while the page is open. No admin needed.
- **GitHub:** `gh.py` reads your public profile and commit search every 15 minutes. No token needed. If a request fails, the last good data stays up.
- **Casting:** [catt](https://github.com/skorokithakis/catt) opens the page on the Hub. If the Hub stops asking for data for 90 seconds, it gets cast again.
- **Staying up:** the Hub closes a cast after about 10 minutes if nothing is playing, so the page loads a 1px image every 9 minutes. That idea, and the fix that lets touch through, come from [ha-catt-fix](https://github.com/swiergot/ha-catt-fix).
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
   powershell -ExecutionPolicy Bypass -File install.ps1 -Hub "Hub name or IP" -GitHub your-username
   ```
   Leave out `-GitHub` to skip the GitHub screen.

It starts straight away, and again at every login. Check-ins run from 7:00 to 23:30. Change that with `-From 9 -To 21`.

To stop it until the next login, run `stop.ps1`. To remove it, run `uninstall.ps1`. Both run the same way as `install.ps1`.

To see the page without a Hub, run `python hub.py --github your-username` and open http://localhost:8765. Add `--port 8767` if it's already running. You can swipe with the mouse.

## Voice

Say **"Hey Claude, why is the sky blue?"** or **"Hey Jarvis, open Spotify"**. The PC's microphone listens, and the Hub shows the answer and speaks it.

| Working | Answered |
|---|---|
| ![Working screen: an animated star, a status word, seconds and tokens](screenshot-thinking.png) | ![Answer screen: the question, the answer, and how long it took](screenshot-answer.png) |

- **Feedback:** "Hearing you" shows as soon as it picks up a voice, and the full screen says "Listening" once it hears the wake phrase.
- **Follow-ups:** it remembers the last 8 questions, until 30 quiet minutes pass.
- **Characters:** say "switch to the villain". There's `jarvis`, `butler`, `villain`, `duchess`, `newsreader` and `robot`, each with its own voice, sound effect and manner. Add your own in `characters.py`.
- **PC control:** open Spotify, Chrome, YouTube or Discord, search YouTube, Spotify or Google, play, pause, skip, change the volume, lock the PC, or ask how the PC is doing. It can only do what's listed in `actions.py`.

### Set it up

You need the dashboard running, a microphone, and about 1.5 GB of disk space. The Hub's own microphone can't be used, because web pages on it aren't given access.

1. Let the Hub reach it, from an **admin** PowerShell. Use your Hub's IP, which `python -m catt.cli scan` shows:
   ```powershell
   New-NetFirewallRule -DisplayName "Claude Hub Voice" -Direction Inbound -Protocol TCP -LocalPort 8766 -RemoteAddress HUB_IP -Action Allow
   ```
2. Install and start it. This downloads about 630 MB of speech models:
   ```powershell
   powershell -ExecutionPolicy Bypass -File install-voice.ps1 -Hub "Hub name or IP"
   ```
   Add `-Mic "part of its name"` to use a microphone other than Windows' default, and `-AtLogin` to start it at every login.
3. **Tap the Hub once.** It blocks sound until the page has been tapped, and again each time the page reloads.
4. If it mishears you, run `python voice.py teach`. It learns how "Hey Claude" sounds in your accent.
5. For better voices, make an [ElevenLabs](https://elevenlabs.io) API key with Text to Speech access and run `python voice.py key`. Without one, or if it runs out, a voice on your PC is used.

To stop it, run `stop-voice.ps1`. Add `-Uninstall` to stop it starting at login too.

### Privacy

- Listening and speech recognition run on your PC. Sound is never saved or sent anywhere. If it nearly hears the wake phrase, those two words go in the log.
- After "Hey Claude", the text of your question goes to Claude. If you use ElevenLabs, the text of the answer goes there.
- Only the Hub and the PC itself can open the voice page.
- Keys, settings and the log are kept in `%LOCALAPPDATA%\claude-hub-voice`, outside this folder.

### How it works

`voice.py` serves the dashboard again on port 8766 with the answers drawn on top, so `hub.py` doesn't change. `ears.py` uses [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) to spot the wake phrase, turn speech into text and speak. Questions go to a Claude Code process that has no tools.

## Troubleshooting

| Problem | Try |
|---|---|
| `scan` finds nothing, or ping says "General failure" | Turn off your VPN, or turn on its "Allow LAN connections" setting |
| Hub is stuck on "DashCast" | The Hub can't reach the PC. Check the firewall rule. If Windows ever asked about Python, it may have added block rules, which win over the allow rule. Turn them off with the command below |
| "Waiting for Claude Code" | Send a message in Claude Code. The limits should appear under the input box |
| Swiping closes the page | Start in the middle, or tap the tabs instead. The Hub uses swipes from the screen edges itself |
| A PC stat shows `--` | Windows doesn't have that counter. GPU stats need Windows 10 or 11 and a recent driver |
| "Hey Claude" does nothing | Look in `%LOCALAPPDATA%\claude-hub-voice\voice.log`. "No wake phrase" means it hears you but not the words, so run `python voice.py teach`. If there is nothing, check the microphone |
| Voice answers are silent | Tap the Hub once |
| "Updated" time is old | The hidden Claude Code session isn't running. Run `claude` in this folder and look for a prompt it could be stuck on |

To turn off block rules for Python, in an **admin** PowerShell:

```powershell
Get-NetFirewallRule -DisplayName "python*.exe" | Where-Object {$_.Action -eq "Block"} | Disable-NetFirewallRule
```

## Limitations

- It takes the screen back about two minutes after the page closes, even if you're watching something else on the Hub.
- Check-ins use a little of your limit and can start a 5-hour window when you aren't using Claude.
- The check-in task expires after 30 days. Logging in again makes a new one.
- Streaks only count the past year, and a day with no contributions yet doesn't break the current one.
- Commits come from GitHub's search, which only covers default branches and can lag a little.
- Anyone on your network can open the page. It shows usage numbers, PC load and public GitHub activity, but no process names or file paths.

Not affiliated with Anthropic or Google.

## License

MIT. The font is [Cascadia Mono](https://github.com/microsoft/cascadia-code), under the SIL Open Font License in `font-license.txt`.
