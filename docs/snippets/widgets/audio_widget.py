"""Use it for a sound that the browser can play, such as an MP3 file. The sound loads when the user presses Play, so its server learns nothing before. For an answer of the agent that is read aloud, the chat has [a button of its own](../../guides/web-channel.md#speak-and-listen).

Keyboard: Tab goes to the player, and Space starts and stops the sound.

Terminal: The title and the address are shown, and Enter opens the sound in the browser.
"""

# --8<-- [start:example]
from ag_ui_kit import Audio

example = Audio(
    url="https://mdn.github.io/shared-assets/audio/t-rex-roar.mp3",
    title="Sound of the toy in order 1044",
)
# --8<-- [end:example]


if __name__ == "__main__":
    from show import show

    show(globals())
