"""Use it for a film that the browser can play, such as an MP4 file. A page with a film, such as one of a video site, is a link in `Links`. The film loads when the user presses Play, so its server learns nothing before.

Keyboard: Tab goes to the player, and Space starts and stops the film.

Terminal: The title and the address are shown, and Enter opens the film in the browser.
"""

# --8<-- [start:example]
from ag_ui_kit import Video

example = Video(
    url="https://mdn.github.io/shared-assets/videos/flower.mp4",
    title="How the flowers of order 1042 open",
)
# --8<-- [end:example]


if __name__ == "__main__":
    from show import show

    show(globals())
