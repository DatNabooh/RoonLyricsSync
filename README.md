<p align="center"><img src="assets/icon.png" width="96" alt="RoonLyricsSync icon"></p>

<h1 align="center">RoonLyricsSync</h1>

<p align="center">
Add time-synced lyrics to your local music library, formatted for Roon.<br>
Windows desktop app · English / Français · MIT
</p>

![RoonLyricsSync screenshot](docs/screenshot_en.png)

RoonLyricsSync scans your music folders, looks up lyrics online (synced line-by-line lyrics first, plain lyrics as a fallback) and writes them into your audio files' tags and/or into `.lrc` files next to each track. Roon then shows them as scrolling lyrics.

*[Version française plus bas.](#français)*

## Features

- **Synced lyrics first.** Queries [LRCLIB](https://lrclib.net) (free, no API key) by artist, title, album and duration, then falls back to its search with a ±3 s duration check. Genius, Musixmatch and Lyrics.ovh can be enabled as extra sources.
- **Roon-compatible output.** Line-by-line `[mm:ss.xx]` timestamps only: word-level tags (`<mm:ss.xx>`) and LRC headers (`[ar:]`, `[ti:]`, `[length:]`…) are removed, 3-decimal timestamps are truncated, `[offset:]` is applied.
- **Your other tags stay untouched.** Only the lyrics field is written: cover art, ReplayGain and custom tags are preserved, and ID3 v2.3 files stay v2.3.
- **Safe by default.**
  - **Dry run** is on by default: it shows exactly what would change without touching any file.
  - Tracks that already have synced lyrics are skipped.
  - Plain lyrics are only replaced when a synced version is found.
  - Instrumentals are detected and skipped.
  - **Force rewrite** (optional) re-fetches and replaces existing lyrics, but synced lyrics are never replaced by plain ones.
- **Output modes:** embedded tags (recommended for Roon), external `.lrc` / `.txt` files, or both.
- **Built for large libraries:** recursive scan, drag and drop of folders, parallel lookups with a configurable per-source rate limit and automatic retries (HTTP 429 / 5xx).
- **Reporting:** a live table with colour-coded results, a before/after lyrics preview (double-click a row), and an export of not-found tracks to CSV or TXT.

### Supported formats

| Format | Extension | Lyrics field |
|---|---|---|
| FLAC | `.flac` | Vorbis `LYRICS` |
| Ogg Vorbis / Opus | `.ogg`, `.opus` | Vorbis `LYRICS` |
| MP3 | `.mp3` | ID3 `USLT` |
| AAC / ALAC | `.m4a`, `.mp4` | MP4 `©lyr` |
| DSD | `.dsf` | ID3 `USLT` |
| WAV | `.wav` | ID3 `USLT` |

## Download

Get the latest Windows build from the [Releases page](https://github.com/DatNabooh/RoonLyricsSync/releases): unzip it and run `RoonLyricsSync.exe`. No Python install needed.

The executable is not code-signed, so Windows SmartScreen may show a warning the first time ("More info" → "Run anyway"). If you prefer, build it yourself from source (see below).

## Quick start

1. Add one or more music folders (button or drag and drop).
2. Keep **Dry run** checked and click **Run simulation**. Double-click any row to compare current and found lyrics.
3. When you're happy with the result, uncheck **Dry run** and click **Run and write**.
4. In Roon, rescan the affected folders if the lyrics don't show up right away.

Back up your library before writing to it for the first time.

### Lyrics sources

| Source | Key | Synced | Plain |
|---|---|---|---|
| LRCLIB | none | yes | yes |
| Genius | free [client access token](https://genius.com/api-clients) | no | yes |
| Musixmatch | [API key](https://developer.musixmatch.com) | depends on your plan | partial on the free plan |
| Lyrics.ovh | none | no | yes |

Keys are entered in the **Settings** tab and stored locally in `%APPDATA%\RoonLyricsSync\config.json`. A source without a key is skipped.

## Run from source

Requires Python 3.11+ on Windows.

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

Run the tests with `.venv\Scripts\python -m pytest tests`.

To build the standalone executable, run `build_exe.bat`. It creates the virtual environment, installs the dependencies and produces `dist\RoonLyricsSync\RoonLyricsSync.exe` with PyInstaller.

## Project layout

```
main.py              entry point (language, theme, icon)
core/                scanning, tag reading/writing, lyrics providers, formatting, rules
ui/                  PySide6 interface (tabs, table, workers, preview dialog)
tests/               pytest suite
```

---

## Français

![Capture d'écran RoonLyricsSync](docs/screenshot_fr.png)

RoonLyricsSync analyse vos dossiers de musique et récupère les paroles en ligne, synchronisées ligne par ligne en priorité, sinon brutes. Il les écrit ensuite dans les tags des fichiers audio et/ou dans des fichiers `.lrc` à côté des pistes, au format attendu par Roon.

- Source principale : LRCLIB, gratuit et sans clé. Genius, Musixmatch et Lyrics.ovh sont activables en option dans l'onglet Paramètres.
- Seul le champ des paroles est modifié : pochettes, ReplayGain et tags personnalisés sont conservés.
- Le **mode simulation** est activé par défaut : il montre ce qui serait modifié sans toucher aux fichiers.
- Règles par défaut :
  - les pistes déjà synchronisées sont ignorées ;
  - des paroles brutes ne sont remplacées que par une version synchronisée ;
  - les morceaux instrumentaux sont détectés et ignorés ;
  - l'option **Forcer la réécriture** remplace les paroles existantes, sans jamais remplacer des paroles synchronisées par des brutes.
- Interface en français ou en anglais : la langue du système est détectée automatiquement et peut être changée dans les Paramètres.

**Installation :** téléchargez la dernière version sur la [page Releases](https://github.com/DatNabooh/RoonLyricsSync/releases), décompressez l'archive et lancez `RoonLyricsSync.exe`. L'exécutable n'est pas signé : Windows SmartScreen peut afficher un avertissement au premier lancement (« Informations complémentaires » → « Exécuter quand même »).

Pensez à sauvegarder votre bibliothèque avant la première écriture réelle.

## License

[MIT](LICENSE)
