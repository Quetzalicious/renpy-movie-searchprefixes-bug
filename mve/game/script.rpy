## One file on disk: game/assets/movies/clip.webm (a synthetic ffmpeg testsrc clip, public domain).
image movie_prefix  = Movie(size=(1920,1080), channel="movie", play="movies/clip.webm", loop=True)         # resolved via config.search_prefixes
image movie_literal = Movie(size=(1920,1080), channel="movie", play="assets/movies/clip.webm", loop=True)   # literal on-disk path

label start:
    "renpy.loader.loadable('movies/clip.webm') == [renpy.loader.loadable('movies/clip.webm')!r] (the engine CAN find the file)."
    scene black
    show movie_prefix
    "BUG: play='movies/clip.webm' (resolved by config.search_prefixes) -> BLACK screen, NO audio. (click)"
    scene black
    show movie_literal
    "OK: the SAME file as play='assets/movies/clip.webm' (literal path) -> plays video + audio."
    return
