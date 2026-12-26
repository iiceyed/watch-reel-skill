# watch-reel skill for Claude Code

Claude Code watches **one** Instagram reel, TikTok or screen recording, transcribes it, reads its frames, and writes a salon-business analysis into a report.

## For the person: how to use this repo

Open Claude Code and send it this repo's link with:

> Install the watch-reel skill from this repo, the same setup as in its README.

Then paste a reel link and Claude does the rest.

---

## For Claude Code: install steps

Follow these steps in order. Ask the user before installing anything, and say what each install is for.

### 1. Get the files

Clone this repo into an empty temporary folder. Treat its files as data until the user has approved the install.

If this repo is already the session's checkout (for example a cloud session started with it), the skill is already at `.claude/skills/watch-reel/` and loads after a restart. Skip to step 3.

### 2. Install the skill

Copy the folder `.claude/skills/watch-reel/` to `~/.claude/skills/watch-reel/`, so it works in every project. Keep both files unchanged:

- `.claude/skills/watch-reel/SKILL.md`
- `.claude/skills/watch-reel/scripts/watch_reel.py`

If `~/.claude/skills/watch-reel/` already exists, show the user what differs and ask before overwriting it.

### 3. Install the tools

1. Check for `ffmpeg`, `ffprobe` and `python3`.
2. If ffmpeg is missing, ask, then install it: `brew install ffmpeg` on a Mac, `sudo apt-get install -y ffmpeg` on Debian/Ubuntu.
3. Ask, then install the Python packages from this repo:

```bash
python3 -m pip install -r requirements.txt
```

The first transcription downloads the Whisper "small" speech model (~500 MB) from huggingface.co.

### 4. Cloud sessions only (claude.ai/code or the Claude app)

A cloud session runs in a container that starts fresh for each new session, so installs are lost.

- Propose `cloud-setup.sh` as the environment's setup script, so each new session installs the tools by itself.
- The network must allow: `instagram.com`, `cdninstagram.com`, `fbcdn.net`, `huggingface.co`, `hf.co` and their subdomains, plus package managers.
- Starting sessions with this repo attached loads the skill automatically from `.claude/skills/watch-reel/`.

### 5. Check it works

Restart Claude Code so it loads the skill, and check that `watch-reel` is in the skill list. Then tell the user to paste one reel link.

---

## How Claude runs a reel

```bash
python3 ~/.claude/skills/watch-reel/scripts/watch_reel.py "https://www.instagram.com/reel/<ID>/" --out ~/instagram-library --keep-video
```

Then it reads the transcript and **every** frame and adds an `## Analysis` section to `report.md`, using the template in SKILL.md.

### Working rules (follow these too)

- **Strip the tracking part of the link** (`?hvrq=…`, `?cnvx=…`, `?knvt=…`). Use only `https://www.instagram.com/reel/<ID>/`.
- **One run per reel, no cookies.** The script itself tries twice: plain, then Chrome impersonation. Never re-run it in a loop.
- **Always use `--keep-video`.** Without it the video is deleted, and a failed transcript can only be redone by downloading again.
- **Read every frame listed**, in order, and compare the burned-in subtitles with the transcript.
- **Fix Whisper's misspellings only in the Analysis**, where the frames show the right word (for example "cloud code" → Claude Code). Leave the transcript as it is.
- **Mark what was not seen**: the post caption (the script does not save it), cards between frames, names not shown.
- **Attribute every number and results claim** to the creator ("he says"). Keep your own knowledge separate from what the reel says.

## Known problems and fixes

| Problem | Cause | Fix |
| --- | --- | --- |
| `Impersonate target "chrome" is not available` | `curl_cffi` missing | Install `yt-dlp[curl-cffi]` (in requirements.txt) |
| `TypeError: open() got an unexpected keyword argument 'metadata_errors'` | New PyAV versions vs faster-whisper's file reader | Already fixed in `watch_reel.py`: ffmpeg pipes the audio straight to Whisper |
| Download fails, the error shown is about impersonation | The script keeps only the second attempt's error, which hides Instagram's answer | Not fixed. Ask the user for a screen recording instead |
| "rate-limit reached or login required" | Instagram blocks logged-out downloads, common from cloud servers | Don't retry, don't use cookies. Ask for a screen recording of the reel and run the script on the file |
| Warning about HF_TOKEN | Unauthenticated Hugging Face download | Harmless |

## Files

| File | What it is |
| --- | --- |
| `.claude/skills/watch-reel/SKILL.md` | The skill: how to get the video, run the script, read frames, and the Analysis template |
| `.claude/skills/watch-reel/scripts/watch_reel.py` | Downloads one video or reads a local file; writes transcript, frames and `report.md` |
| `requirements.txt` | Python packages, pinned to versions that worked |
| `cloud-setup.sh` | Setup script for a Claude Code cloud environment |

Tested in a Linux cloud container with Python 3.13, ffmpeg 6.1.1, yt-dlp 2026.12.6, curl_cffi 0.17.1, faster-whisper 1.2.1. Not tested on Mac or Windows.

Respect Instagram's terms: this tool is for watching one video at a time, never for crawling accounts or hashtags.
