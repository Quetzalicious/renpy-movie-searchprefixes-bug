# `Movie()` silently never plays when its `play=` path only becomes loadable after the image is defined

A `Movie()` whose `play=` path resolves through `config.search_prefixes` renders as a **black, silent
screen** if `search_prefixes` is configured *after* the `image NAME = Movie(...)` statement runs.
`Movie.__init__` decides **once, at construction time**, whether the play path is playable, and never
re-checks — so if the path isn't loadable yet, the movie never starts. The native decoder is never
reached. **Cross-platform** (desktop + Android).

## Environment

- Ren'Py **8.5.3** (latest stable) and **8.6.0.x nightly** (latest) — both affected.
- Reproduced on **desktop (Linux)** and **Android** (RAPT build, physical Galaxy Tab S8+).
- Ren'Py's bundled **FFmpeg 4.3.1** — confirmed *not* the cause (see [Root cause](#root-cause-exact-lines)).

## How this was found

While porting a Ren'Py game to Android, an asset pipeline re-compressed the movies and redirected the
game's references to the converted copies via `config.search_prefixes` — installed from a generated
`.rpy` at a late init priority (`init 1000`), without editing the game's own `Movie(play=...)` lines.
Every movie referenced by a path then played as a **black screen with no audio** on the device, while
the *same files played fine on desktop*. It first looked Android-specific. It is not: it's a
construction-time ordering bug in `Movie`, and desktop reproduces it under the same conditions (the
desktop builds that "worked" simply happened to dodge the ordering — see
[Why it looked intermittent](#why-it-looked-intermittent-and-android-only-at-first)).

## Reproduction

The project in [`mve/`](mve/) — run it on desktop, or install a prebuilt APK from the
**[Releases](../../releases)** page. One real movie file is on disk:
`game/assets/movies/clip.webm` (a public-domain ffmpeg `testsrc` clip).

`game/options.rpy`:

```renpy
init 1000 python:                       # search_prefixes configured LATE (after the image statements)
    config.search_prefixes = ["assets/"] + list(config.search_prefixes)
```

`game/script.rpy`:

```renpy
image movie_prefix  = Movie(play="movies/clip.webm")          # resolves to assets/movies/clip.webm via search_prefixes
image movie_literal = Movie(play="assets/movies/clip.webm")   # literal path (same file)

label splashscreen:
    scene black
    show movie_prefix     # black + silent
    pause
    scene black
    show movie_literal    # plays
    return
```

**Expected:** both play — `renpy.loader.loadable("movies/clip.webm", directory="audio")` returns
`True`, so the engine *can* find the file.
**Actual:** `movie_prefix` is black + silent; `movie_literal` plays. Same file on disk.

**The whole bug in one line:** move the `search_prefixes` assignment to `init -10` (i.e. *before* the
image statements) and `movie_prefix` plays.

## Proof (runtime trace)

[`tools/_rstrace.rpy`](tools/_rstrace.rpy) monkeypatches `renpysound.play` and `get_movie_texture`
and logs to `logcat` / stdout. With `search_prefixes` at **init 1000** (desktop *and* Android):

```
=== SHOW PREFIX (movies/clip.webm) ===
get_movie_texture ch='_movie_1' playing=None tex=None      (forever — renpysound.play is NEVER called)
=== SHOW LITERAL (assets/movies/clip.webm) ===
renpysound.play ch=1 name='assets/movies/clip.webm' -> OK
get_movie_texture ch='_movie_2' playing='assets/...' tex=OK
```

With `search_prefixes` at **init -10** (before the image statements):

```
=== SHOW PREFIX (movies/clip.webm) ===
renpysound.play ch=0 name='movies/clip.webm' -> OK
get_movie_texture playing='movies/clip.webm' tex=OK        (plays)
```

In the failing case `renpysound.play` is never called — playback never starts; `_play` was `None`
from construction.

## Root cause (exact lines)

`renpy/display/video.py`, `Movie.__init__`:

```python
self._original_play = play
if (play is not None) and self.any_loadable(play):
    self._play = play          # _play is set ONLY if loadable at CONSTRUCTION time
```

`Movie.play()` (same file):

```python
if (self._play is None) and (old_play is None):
    return                      # _play is None -> playback never starts
```

`any_loadable()` calls `renpy.loader.loadable(name, directory="audio")`, which honors
`config.search_prefixes`. So the outcome depends entirely on **when** the `Movie` is constructed
relative to when `search_prefixes` (and the shipped files) are in place. An
`image NAME = Movie(play=...)` statement constructs the `Movie` during init; if `search_prefixes` is
set later, `any_loadable()` is `False` at that moment, `_play` stays `None`, and it is never
re-evaluated before the movie is shown.

It is **not** an FFmpeg problem: desktop and Android use the same FFmpeg 4.3.1, and in
`libavformat/utils.c` `init_input()` takes the `if (s->pb)` branch (Ren'Py always sets a custom
`AVIOContext`) and returns after probing **without ever opening the filename**. Playback simply never
reaches the decoder.

## Why it looked intermittent (and Android-only at first)

Whether a given movie plays comes down to one thing: did `_play` survive to show time?

- **Loadable at construction** — literal path; or `search_prefixes` set early; or a real file exists
  at the literal path (a "decoy", even if its bytes are never used) → `_play` set → plays.
- **Re-validated before showing** — `after_setstate()` re-runs `any_loadable()` on unpickle/rollback,
  so a flow that round-trips the displayable through rollback (e.g. reached well after init via
  `label start`) can recover `_play`. Early shows (`label splashscreen`, or movies shown soon after
  start) don't, so they stay black. This is why the *same* project played via one label and was black
  via another — and why it first looked Android-specific.
- **Channel reuse** can also mask it — if a movie of the same file is already looping on the channel,
  a later `Movie` that resolves to it appears to keep playing.

## Suggested fix

Don't permanently drop `_play` based on **construction-time** loadability. Either re-check
`any_loadable(self._original_play)` in `play()`/`start()` (as `after_setstate` already does), or set
`_play = play` unconditionally and decide playability at play time, when `search_prefixes` and the
shipped files are guaranteed to be in place.

**Workarounds (no engine change):** configure `config.search_prefixes` *before* the game's `image`
statements (early init), or ship movies at a path that is loadable at construction (their literal
`play=` path).

## What's in this repo

- [`mve/`](mve/) — the minimal reproduction project (runs on desktop; builds for Android).
- [`tools/_rstrace.rpy`](tools/_rstrace.rpy) — the runtime trace harness used above (drop into any
  project's `game/`, then grep `RSTRACE` in `logcat`/stdout).
- [`screenshots/`](screenshots/) — on-device captures (prefix black, literal plays, the loadable/decoy
  checks).
- **Prebuilt APKs** (Ren'Py 8.5.3 and 8.6.0-nightly) — on the **[Releases](../../releases)** page
  (kept out of git; they're build artifacts).
