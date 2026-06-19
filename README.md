# `Movie()` never plays (black + silent) when its `play=` path only resolves via `config.search_prefixes` set after the image is defined

## Summary

`Movie.__init__` records the play path as playable **only if it is loadable at the moment the `Movie`
is constructed**. An `image NAME = Movie(play=...)` statement constructs the `Movie` during **init**.
If the play path only becomes loadable *later* — e.g. `config.search_prefixes` is configured at a
later init priority, or the literal file is excluded from the build and only a prefixed copy ships —
then at construction time `any_loadable()` is `False`, the internal `_play` stays `None`, and the
movie **never starts** (black screen, no audio). The native decoder/ffmpeg is never even reached.

This is **cross-platform** (reproduced on Android *and* desktop), not Android-specific. It surfaces
constantly with asset-pipeline / overlay setups that (a) reference movies by a path and (b) install
`config.search_prefixes` after the game's `image` statements.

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

`any_loadable()` uses `renpy.loader.loadable(name, directory="audio")`, which honors
`config.search_prefixes`. So the result depends entirely on **when** the `Movie` is constructed
relative to when `search_prefixes` (and the shipped files) are in place.

## Reproduction

`mve/` (run on desktop, or install an APK from `apks/`). One real file on disk:
`game/assets/movies/clip.webm` (a public-domain ffmpeg `testsrc` clip). `options.rpy`:

```renpy
init 1000 python:                       # <- search_prefixes configured LATE (after image statements)
    config.search_prefixes = ["assets/"] + list(config.search_prefixes)
```

`script.rpy`:

```renpy
image movie_prefix  = Movie(play="movies/clip.webm")          # resolves to assets/movies/clip.webm — via search_prefixes
image movie_literal = Movie(play="assets/movies/clip.webm")   # literal path (same file)
label splashscreen:
    scene black
    show movie_prefix     # BLACK + silent
    pause
    scene black
    show movie_literal    # plays
    return
```

- `movie_prefix` → **black, no audio**. `movie_literal` → **plays**. Same file.
- Move the `search_prefixes` line to `init -10` (before the image statements) → `movie_prefix`
  **plays**. That one-line timing change is the whole bug.

## Proof (Tier-1 trace)

`tools/_rstrace.rpy` monkeypatches `renpysound.play` and `get_movie_texture` and logs to `logcat` /
stdout. With `search_prefixes` at **init 1000** (Android *and* desktop):

```
=== SHOW PREFIX (movies/clip.webm) ===
get_movie_texture ch='_movie_1' playing=None tex=None          (forever — renpysound.play NEVER called)
=== SHOW LITERAL (assets/movies/clip.webm) ===
renpysound.play ch=1 name='assets/movies/clip.webm' -> OK
get_movie_texture ch='_movie_2' playing='assets/...' tex=OK
```

With `search_prefixes` at **init -10** (before the image statements):

```
=== SHOW PREFIX (movies/clip.webm) ===
renpysound.play ch=0 name='movies/clip.webm' -> OK
get_movie_texture playing='movies/clip.webm' tex=OK            (plays)
```

So the failing case never calls `renpysound.play` — `_play` was `None` from construction.

## Why it looked intermittent / Android-only

Whether a given movie plays depends only on whether `_play` survived to show time:

- **Loadable at construction** (literal path; or `search_prefixes` set early; or a real file exists at
  the literal path — the "decoy") → `_play` set → plays.
- **Re-validated before showing**: `after_setstate()` re-runs `any_loadable()` on
  unpickle/rollback, so a flow that round-trips the displayable through rollback (e.g. reached well
  after init via `label start`) can recover `_play`. Early/`splashscreen` shows don't, so they stay
  black — which is why the same project "played" via one label and was black via another, and looked
  Android-specific.
- **Channel reuse** can also mask it: if a movie of the same file is already looping on the channel,
  a later `Movie` that resolves to it appears to "play".

It is *not* ffmpeg: desktop and Android use the **same FFmpeg 4.3.1**, and `init_input()` with
`ctx->pb` set never opens the filename — playback simply never starts.

## Suggested fix

Don't permanently drop `_play` based on **construction-time** loadability. Either re-check
`any_loadable(self._original_play)` in `play()`/`start()` (as `after_setstate` already does), or set
`_play = play` unconditionally and decide playability at play time, when `search_prefixes` and the
shipped files are guaranteed to be in place.

**Workarounds (no engine change):** configure `config.search_prefixes` *before* the game's `image`
statements (early init), or ship movies at a path that is loadable at construction (their literal
`play=` path).
