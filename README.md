# Nova: your own floating AI assistant for Windows

Nova is a glowing orb that floats on your screen. Click it, type to it, or just say **"Hey Nova…"**, and it works on your laptop for you: running commands, managing files, opening and closing apps, controlling volume and music, typing in the browser, searching the web, remembering things and reminding you.

**Nova always asks you before it creates, changes, moves, closes, types or deletes anything.**

---

## Setup (one time, about 10 minutes)

### 1. Install Python
Download **Python 3.12** from python.org. During setup, tick **"Add python.exe to PATH"**.

### 2. Install Nova
Unzip the `NovaAgent` folder somewhere permanent, for example `C:\NovaAgent`, then double-click **`Install.bat`**.

> If PyAudio fails to install, voice won't work, but everything else will. Make sure you are using Python 3.12, then run `Install.bat` again.

### 3. Pick Nova's brain and get a key
You only need **one** of these, and you can switch any time from the orb menu (**AI brain**).

| Brain | Cost | Get a key |
|---|---|---|
| **Gemini** (Google) | **Free tier**, no card needed. Limited requests per minute and per day. Google may use free-tier data to improve its products. | aistudio.google.com/apikey → **Create API key** |
| **Grok** (xAI) | New accounts get **free starting credits**. After that it's paid per use. | console.x.ai → API Keys |
| **Claude** (Anthropic) | Paid per use, about $5 to start. Separate from a Claude Pro plan. The smartest option for laptop tasks. | console.anthropic.com → API Keys |

**Tip:** start with Gemini for free. If you hit the daily limit, or want Nova to be smarter, switch to Grok or Claude. Your memory, reminders and settings stay the same.

### 4. Start Nova
Double-click **`Start Nova.bat`**. The orb appears at the bottom-right of your screen, and the chat opens and asks for your key.
1. Click **⚙ Settings**.
2. Choose the **AI brain** and paste its **API key**.
3. Click **Test**. This checks the key and loads the models your account can use.
4. Click **Save**.

If nothing appears, run **`Start Nova debug.bat`** instead. It shows any error messages.

---

## Using Nova

| Action | How |
|---|---|
| Open or close chat | Click the orb, or click the tray icon |
| Move the orb | Drag it |
| Menu | Right-click the orb or the tray icon |
| Talk | 🎤 button, or "Listen now" in the menu |
| Hands-free | Turn on the **Wake word**, then say "Hey Nova, open Chrome" |
| Stop a task | ■ button |
| Hide chat | ✕ or Esc. The orb stays on screen. |

**Orb colours:** purple = ready · blue with a spinning ring = working · green with bars = listening · red dot = new message or reminder

### Things to try
- *find all photos bigger than 5 MB in Downloads and sort them into a folder*
- *how much space is left on my C drive?*
- *which apps are using the most memory?*
- *open Chrome and search YouTube for canvas painting tutorials*
- *set volume to 30* · *pause the music* · *next song*
- *open notepad and write a to-do list for tomorrow*
- *close Spotify*
- *remember my paintings are in D:\Art*
- *remind me at 5pm to post on Etsy*
- *every morning at 9, check my Downloads folder and tell me what's new* (a scheduled task)
- Urdu and Roman Urdu work too: *meri Downloads ki purani files dikhao*

---

## Permission and safety
- **Runs without asking:** read-only actions like listing, searching, checking disk space, opening apps or websites, volume and music, and saving a memory.
- **Always asks first:** creating, changing, moving or renaming files, closing apps, typing or pressing keys in other windows, creating or cancelling reminders, deleting memories, and installing anything.
- **Deleting** only moves things to the **Recycle Bin**, so you can restore them.
- The permission window shows the **exact command**. Pressing Enter means **Deny**, and if you don't answer within 3 minutes it denies automatically.
- Permission is always given by **clicking**, never by voice.
- Want it to ask for everything? Turn on **Settings → Ask permission for EVERY action**.

## Settings (⚙)
AI brain (Gemini / Grok / Claude) with a separate key and model for each · **Test** button · assistant name (rename it to anything; the wake word follows the name) · voice language (English or Urdu) · wake word · spoken answers · web search · Start with Windows.

## Privacy
- Your settings, memory and reminders are stored only on your laptop in `%APPDATA%\NovaAgent`.
- Your requests and command outputs are sent to the AI brain you picked (Google, xAI or Anthropic) to work out what to do.
- With Gemini or Grok, web searches go through DuckDuckGo. Claude uses its own built-in search.
- Voice is converted to text by Google's speech service. When the wake word is ON, short audio clips are checked for "Hey Nova". You can switch it off from the orb's menu at any time.

## Project structure (for adding features later)
```
NovaAgent/
├── main.py                 start point
├── nova/
│   ├── app.py              connects everything (orb, chat, tray, voice, reminders)
│   ├── core/
│   │   ├── brain.py        the AI agent loop + system instructions
│   │   ├── providers.py    AI brains: Claude, Gemini, Grok (add more here)
│   │   ├── safety.py       decides which commands need permission
│   │   ├── memory.py       long-term memory
│   │   ├── scheduler.py    reminders and scheduled tasks
│   │   ├── voice.py        listening, speaking, wake word
│   │   └── config.py       settings and Start with Windows
│   ├── tools/              Nova's skills (add a new file here to teach it something new)
│   │   ├── system.py       commands, files, Recycle Bin
│   │   ├── apps.py         open/close apps, volume, music, typing, shortcuts
│   │   ├── web.py          websites, browser searches, free web search, page reading
│   │   └── organizer.py    memory and reminder tools
│   └── ui/                 interface: orb, chat panel, dialogs, theme
```

## Troubleshooting
- **"API key was rejected"**: check the key in Settings (click **Test**), and check that your account has credit.
- **"You've hit this AI's free limit"**: Gemini's free tier has per-minute and per-day limits. Wait a bit, or switch brain from the orb menu.
- **"Model not available"**: model names change over time. Click **Test** in Settings and pick a model from the list.
- **Mic does nothing**: check Windows Settings → Privacy → Microphone, and that PyAudio installed correctly.
- **Wake word misses you**: speak clearly ("Hey Nova" + pause), or give the assistant a more distinctive name in Settings.
- **"Web search isn't available"**: turn off web search in Settings.
- **Typing went into the wrong window**: ask Nova to open or focus the app first, e.g. "open Chrome, then type…".
