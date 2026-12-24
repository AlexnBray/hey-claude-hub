# Hey Claude Hub

**Talk to Claude on a Google Nest Hub.** Say "Hey Claude" and it answers on the screen and out loud, as a polite AI, a weary butler or a theatrical villain. The rest of the time it's a dashboard for your Claude limits, your PC and your GitHub.

No rooting or custom firmware. A Windows PC does the listening and casts a web page to the Hub.

| Working | Answered |
|---|---|
| ![Working screen: an animated star, the word Deliberating and a timer](screenshot-thinking.png) | ![Answer screen: the question, the answer, and how long it took](screenshot-answer.png) |

## What you can say

- **Ask anything:** "Hey Claude, why is the sky blue?" Then follow up. It remembers the last 8 questions, until 30 quiet minutes pass.
- **Change who answers:** "Hey Claude, switch to the villain." There's `jarvis`, `butler`, `villain`, `duchess`, `newsreader` and `robot`, each with its own voice, sound effect and manner.
- **Control the PC:** "Hey Claude, open Spotify." It can also open Chrome, YouTube or Discord, search YouTube, Spotify or Google, play, pause, skip, change the volume, lock the PC, or tell you how the PC is doing.

"Hey Jarvis" works too, and you can talk over an answer to interrupt it.

## The dashboard

| Usage | PC | GitHub |
|---|---|---|
| ![Usage screen: session and weekly limits as bars](screenshot-usage.png) | ![PC screen: CPU, memory, disk, Wi-Fi and GPU graphs](screenshot-pc.png) | ![GitHub screen: heatmap, streaks and commits](screenshot-github.png) |

*Screenshots use sample data.*

- **Usage:** your 5-hour session and weekly limits, and when they reset
- **PC:** CPU, memory, disk C:, Wi-Fi and GPU, with live 60-second graphs
- **GitHub:** contribution heatmap, streaks and latest public commits (optional)

Swipe between screens, or tap a tab. It stays where you leave it.

## Setup

You need:

- A Google Nest Hub on the same network as the PC
- Windows 10 or 11, with the PC left on
- [Python 3](https://www.python.org/downloads/)
- [Claude Code](https://code.claude.com/docs/en/setup), logged in to a paid Claude plan
- For voice: a microphone on the PC and about 1.5 GB of disk space

1. In PowerShell, get the code and run `claude` once in its folder. Trust the folder, then exit.
   ```powershell
   git clone https://github.com/AlexnBray/hey-claude-hub
   cd hey-claude-hub
   claude
   ```
2. Install it:
   ```powershell
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```
   It looks for your Hub, downloads about 630 MB of speech models, and starts. Windows asks for permission once, to let the Hub reach the PC. If it can't find the Hub, add `-Hub` and its IP address, which is in the Google Home app under the Hub's device information.
3. When the dashboard appears, **tap the Hub once**. It blocks sound until the page has been tapped, and again each time the page reloads.

It starts again by itself at every login.

| Option | What it does |
|---|---|
| `-Hub "name or IP"` | Choose the Hub, if it can't be found or you have more than one |
| `-GitHub your-username` | Add the GitHub screen |
| `-Mic "part of its name"` | Use a microphone other than Windows' default |
| `-NoVoice` | Only install the dashboard |
| `-NoFirewall` | Don't add firewall rules |
| `-From 9 -To 21` | Hours for [check-ins](#how-it-works). The default is 7:00 to 23:30 |

To stop it until the next login, run `stop.ps1`. To remove it, run `uninstall.ps1`. Both run the same way as `install.ps1`.

### Better voices

Without a key, a voice on your PC speaks. For much better ones, make an [ElevenLabs](https://elevenlabs.io) API key with Text to Speech access, then run:

```powershell
python voice.py key
```

If it runs out or can't be reached, the PC's voice takes over.

### If it mishears you

This takes a minute and learns how "Hey Claude" sounds in your accent:

```powershell
python voice.py teach
```

### Make it yours

- **Characters** are in `characters.py`: a voice, a sound effect and a one-line personality each.
- **PC actions** are in `actions.py`. Claude can only pick from that list.

## Privacy and safety

- Listening and speech recognition run on your PC. Sound is never saved or sent anywhere. If it nearly hears the wake phrase, those two words go in the log.
- After the wake phrase, the text of your question goes to Claude. If you use ElevenLabs, the text of the answer goes there.
- The Claude that answers has no tools, so a misheard sentence can't touch your files.
- Only the Hub and the PC itself can open the voice page. Anyone on your network can open the dashboard, which shows usage numbers, PC load and public GitHub activity, but no process names or file paths.
- Keys, settings and the log are kept in `%LOCALAPPDATA%\claude-hub-voice`, outside this folder.

## How it works

- **Limits:** Claude Code passes your current limits to its [status line](https://code.claude.com/docs/en/statusline) command. `hub.py status` is that command, and saves them to `~/.claude/hub.json`. The installer replaces any status line you have and keeps a backup in `settings.json.bak`.
- **Check-ins:** the limits only refresh when Claude Code gets a reply. A hidden Claude Code session sends a tiny Haiku message every 30 minutes, which also picks up usage from your phone, the web and other computers.
- **Page:** `hub.py` serves the dashboard on port 8765. `voice.py` serves it again on port 8766 with the answers drawn on top.
- **Listening:** `ears.py` uses [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) to spot the wake phrase and turn speech into text. It uses the PC's microphone because web pages on the Hub can't use the Hub's own.
- **PC stats:** `pc.py` reads the same Windows counters as Task Manager once a second, only while the page is open. No admin needed.
- **GitHub:** `gh.py` reads your public profile and commit search every 15 minutes. No token needed. If a request fails, the last good data stays up.
- **Casting:** [catt](https://github.com/skorokithakis/catt) opens the page on the Hub. If the Hub stops asking for data, it gets cast again.
- **Staying up:** the Hub closes a cast after about 10 minutes if nothing is playing, so the page loads a 1px image every 9 minutes. That idea, and the fix that lets touch through, come from [ha-catt-fix](https://github.com/swiergot/ha-catt-fix).

To see the dashboard without a Hub, run `python hub.py --github your-username` and open http://localhost:8765. Add `--port 8767` if it's already running. You can swipe with the mouse.

## Troubleshooting

| Problem | Try |
|---|---|
| The installer can't find the Hub, or ping says "General failure" | Give its address with `-Hub`. Turn off your VPN, or turn on its "Allow LAN connections" setting |
| Hub is stuck on "DashCast" | The Hub can't reach the PC. Check the [firewall rules](#firewall-rules) |
| "Hey Claude" does nothing | Look in `%LOCALAPPDATA%\claude-hub-voice\voice.log`. "No wake phrase" means it hears you but not the words, so run `python voice.py teach`. If there is nothing, check the microphone |
| Answers are silent | Tap the Hub once |
| "Can't reach the PC" | The PC is off, asleep or has lost its network |
| "Hey Claude" wakes Google instead | Switch off the microphone on the back of the Hub |
| "Waiting for Claude Code" | Send a message in Claude Code. The limits should appear under the input box |
| Swiping closes the page | Start in the middle, or tap the tabs instead. The Hub uses swipes from the screen edges itself |
| A PC stat shows `--` | Windows doesn't have that counter. GPU stats need Windows 10 or 11 and a recent driver |
| "Updated" time is old | The hidden Claude Code session isn't running. Run `claude` in this folder and look for a prompt it could be stuck on |

### Firewall rules

The installer adds these. To add them by hand, use an **admin** PowerShell:

```powershell
New-NetFirewallRule -DisplayName "Claude Hub" -Direction Inbound -Protocol TCP -LocalPort 8765 -RemoteAddress LocalSubnet -Action Allow
New-NetFirewallRule -DisplayName "Claude Hub Voice" -Direction Inbound -Protocol TCP -LocalPort 8766 -RemoteAddress LocalSubnet -Action Allow
```

If Windows ever asked about Python, it may have added block rules, which win over these. To turn them off:

```powershell
Get-NetFirewallRule -DisplayName "python*.exe" | Where-Object {$_.Action -eq "Block"} | Disable-NetFirewallRule
```

## Limitations

- Windows only, and the PC has to stay on.
- It takes the screen back about two minutes after the page closes, even if you're watching something else on the Hub.
- Answers and check-ins use a little of your Claude limit. Check-ins can start a 5-hour window when you aren't using Claude.
- The check-in task expires after 30 days. Logging in again makes a new one.
- Claude has no live data here, such as news or weather.
- Streaks only count the past year, and a day with no contributions yet doesn't break the current one.
- Commits come from GitHub's search, which only covers default branches and can lag a little.

## License

[MIT](LICENSE). The font has [its own license](font-license.txt), and so do the speech models the installer downloads.

Not affiliated with Anthropic, Google or ElevenLabs. The characters use stock voices and don't imitate real people.
