init -100 python:
    def _rslog(m):
        print("RSTRACE " + m)
    try:
        import renpy.audio.renpysound as _rps
        _orig_play = _rps.play
        def _tplay(channel, file, name, *a, **kw):
            fn = getattr(file, "name", "?")
            _rslog("renpysound.play ch=%r name=%r type=%s fname=%r" % (channel, name, type(file).__name__, fn))
            try:
                rv = _orig_play(channel, file, name, *a, **kw); _rslog("renpysound.play OK ch=%r" % channel); return rv
            except Exception as e:
                _rslog("renpysound.play EXC %r" % e); raise
        _rps.play = _tplay
        _orig_q = _rps.queue
        def _tq(channel, file, name, *a, **kw):
            _rslog("renpysound.queue ch=%r name=%r type=%s" % (channel, name, type(file).__name__))
            return _orig_q(channel, file, name, *a, **kw)
        _rps.queue = _tq
    except Exception as e:
        _rslog("patch renpysound FAIL %r" % e)
    try:
        import renpy.display.video as _vid, renpy.audio.music as _mus
        _orig_gmt = _vid.get_movie_texture
        _n = [0]
        def _tgmt(channel, *a, **kw):
            tex, new = _orig_gmt(channel, *a, **kw)
            _n[0] += 1
            if _n[0] <= 40 or _n[0] % 120 == 0:
                try: pl = _mus.get_playing(channel)
                except Exception as ex: pl = "ERR:%r" % ex
                _rslog("get_movie_texture#%d ch=%r playing=%r tex=%s new=%r" % (_n[0], channel, pl, "None" if tex is None else "OK", new))
            return tex, new
        _vid.get_movie_texture = _tgmt
    except Exception as e:
        _rslog("patch get_movie_texture FAIL %r" % e)
