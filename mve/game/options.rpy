## Minimal reproduction: Movie() + config.search_prefixes
define config.name = "movie-searchprefixes-bug"
define build.name = "movieprefixbug"
define config.version = "1.0"
define build.application_id = "org.example.movieprefixbug"
define config.screen_width = 1920
define config.screen_height = 1080

init python:
    ## Redirect bare/relative asset lookups into the assets/ subtree. Regular images and audio
    ## referenced this way resolve and display correctly. Movie() does NOT (see script.rpy).
    config.search_prefixes = ["assets/"] + list(config.search_prefixes)
