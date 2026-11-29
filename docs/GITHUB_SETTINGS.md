# GitHub page settings (for search engines and AI answers)

## 0. First upload, through the website (no `git push`, no Actions runs)

The two workflows in `.github/workflows` only start on a version tag (`v*`) or when you press **Run workflow** yourself.
Uploading files never starts a run.

1. On github.com create a **new empty repository** named `clipscript` (Public, no README, no .gitignore, no license: the project has them).
   A new repository keeps old names and old history out of the project.
2. On your PC (Git Bash, inside the project folder): `bash tools/make-upload-batches.sh`. It makes `~/Downloads/clipscript-upload/` with
   folders `01`, `02` and `zz-last-github-workflows`, each at most 90 files (the website accepts 100 per upload). Keys, build output and your test
   environment are never copied, and the script stops if it finds a private key.
3. In the new repository click **uploading an existing file**. Open folder `01`, select everything inside it (`Ctrl+A`), drag it onto the page,
   wait for the list, write the message `Add Clipscript 1.0` and press **Commit changes**. Repeat for `02`, then for `zz-last-github-workflows`.
4. Check that the main page shows `README.md` with the pictures, and that **Actions** shows no runs yet.

Do this once, after the repository is public. It takes five minutes and matters more for discovery than anything else on GitHub.

## 1. About box (repository main page, gear icon next to "About")

**Description** (copy exactly):

> Free Windows app: paste a YouTube, Instagram, TikTok or X link and get a transcript, SRT/VTT subtitles, AI summary and translation. Offline Whisper, no account.

**Website:** leave empty for now (later: your download page).

**Topics** (add all of these, they are how people find the project):

```
video-to-text  youtube-transcript  transcription  speech-to-text  whisper  faster-whisper
subtitles  srt  vtt  instagram  tiktok  twitter  yt-dlp  windows  desktop-app  pywebview
offline  privacy  ai-summary  translation  transcript-generator
```

Tick **Releases** and untick **Packages** and **Deployments** if you do not use them.

## 2. Social preview image

Settings → General → **Social preview** → *Edit* → upload `assets/social-preview.png` (1280 x 640).
This is the picture shown when the link is shared in chat apps and social networks.

## 3. Releases

Create a release on the website: **Releases > Draft a new release > Choose a tag > type `v1.0.0` > Create new tag**. Publishing it creates the tag, which starts the Windows build workflow **once** and attaches the installer. Use this title and start of text so the page ranks for what people type:

> **Clipscript 1.0.0: free YouTube, Instagram, TikTok and X video to text for Windows**
> Download `Clipscript-Setup-1.0.0.exe`. Offline Whisper transcription, SRT and VTT subtitles, AI summary, chapters and translation. No account.

## 4. Keep the README alive

* Search engines and AI assistants quote the first paragraph and the FAQ of the README. Keep them accurate and in plain English.
* Edit `tools/guide/readme.template.md` (not `README.md`) and run `node tools/guide/build.js --docs-only`.
* After changing the interface, run `node tools/guide/build.js` to retake every screenshot.

## 5. Optional later

* **A one-page website (GitHub Pages)**, already built in `docs/index.html` (structured data for Google and AI assistants, the 20 languages, screenshots). Turn it on: Settings > Pages > Deploy from a branch > `main` > `/docs` > Save. It appears at `https://ahoracapzy.github.io/clipscript/` after a minute. After editing the README template run `python tools/make-site.py` to refresh it.
* A short demo video or GIF at the top of the README.
* Real user reviews and a "Used by" line, only when they are real.
