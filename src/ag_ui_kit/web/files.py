"""The files of a message: the ones that the user adds to the message box, and the sent ones."""

from __future__ import annotations

import base64
import time
from collections.abc import Callable, Iterable
from functools import partial
from typing import Any

from nicegui import ui
from nicegui.events import GenericEventArguments, UploadEventArguments

from ag_ui_kit.client.attachments import size_text
from ag_ui_kit.client.errors import AttachmentError
from ag_ui_kit.client.items import Attachment
from ag_ui_kit.client.labels import fill
from ag_ui_kit.client.session import ChatSession
from ag_ui_kit.web.elements import icon_button, switch

_REJECTED = """(files) => emit(files.map(({ file }) => (
    { name: file.name, type: file.type, size: file.size })))"""


def draw_files(
    files: Iterable[Attachment],
    *,
    name: str,
    on_remove: Callable[[Attachment], Any] | None = None,
    remove_label: str = "",
) -> None:
    """Draw files at the current place of the page: a picture as itself, others as a line.

    Args:
        files: The files.
        name: The name of the list, for a screen reader.
        on_remove: Called with a file that the user takes away. Without it, each one stays.
        remove_label: The name of the button for it, with `{name}`.
    """
    with ui.element("div").classes("agk-files").props("role=list") as place:
        place.props["aria-label"] = name
        for file in files:
            look = "agk-picture" if file.is_picture else "agk-file"
            with ui.element("div").classes(look).props("role=listitem"):
                if file.is_picture:
                    picture = ui.element("img")
                    data = base64.b64encode(file.data).decode()
                    picture.props["src"] = f"data:{file.media_type};base64,{data}"
                    picture.props["alt"] = picture.props["title"] = file.name
                else:
                    ui.icon("sym_r_draft").props("aria-hidden=true")
                    ui.label(file.name).classes("agk-file-name")
                    if file.size:
                        ui.label(size_text(file.size)).classes("agk-small")
                if on_remove is not None:
                    label = fill(remove_label, name=file.name)
                    act = partial(on_remove, file)
                    look = "agk-button-default agk-remove"
                    icon_button("sym_r_close", label, act, look)


class Files:
    """The files in the message box, which the user picks, drops or pastes."""

    def __init__(self, session: ChatSession, *, on_change: Callable[[], None]) -> None:
        """Prepare the files. `draw_button` and `draw_list` put them on the page.

        Args:
            session: The conversation, which knows the files that it takes.
            on_change: Called when a file was added or removed.
        """
        self._session = session
        self._labels = session.labels
        self._on_change = on_change
        self._files: list[Attachment] = []
        self._loading = 0
        self._problems: list[str] = []
        self._problems_since = 0.0
        self._problem = ui.label().classes("agk-file-problem").props("role=alert")

    @property
    def is_empty(self) -> bool:
        """Whether the message has no file."""
        return not self._files

    @property
    def is_loading(self) -> bool:
        """Whether a file is still on its way from the browser."""
        return self._loading > 0

    def draw_button(self, chat: ui.element) -> None:
        """Draw the button that opens the files of the user.

        Args:
            chat: The chat, which takes a file that is dropped or pasted into it.
        """
        limits = self._session.attachments
        assert limits is not None, "a chat without attachments has no button for them"
        # The page shows nothing of it, but a hidden element would take no files
        self._loader = ui.upload(
            multiple=True,
            auto_upload=True,
            max_file_size=limits.max_size,
            on_upload=self._take,
        ).classes("agk-loader")
        self._loader.on(
            "added", self._expect, js_handler="(files) => emit(files.length)"
        )
        self._loader.on(
            "failed", self._lose, js_handler="({ files }) => emit(files.length)"
        )
        self._loader.on("rejected", self._refuse, js_handler=_REJECTED)
        key = self._loader.id
        # Otherwise the browser refuses a file that was removed and is chosen again
        self._loader.on("finish", js_handler=f"() => runMethod({key}, 'reset', [])")
        self._button = icon_button("sym_r_add", self._labels.attach)
        self._button.classes("agk-attach")
        # The browser opens the files only for a click that it sees itself
        self._button.on(
            "click",
            self._say_refused,
            js_handler=f"""(event) => "refused" in event.currentTarget.dataset
                ? emit() : runMethod({key}, "pickFiles", [event])""",
        )
        texts = f"getHtmlElement({chat.id}), {key}"
        chat.client.run_javascript(f"agk.takeFiles({texts})")

    def draw_list(self) -> None:
        """Draw the place of the files that the user has added."""
        self._list = ui.element("div").classes("agk-added")

    def show(self) -> None:
        """Follow the agent that is chosen now, which may take no files."""
        if self._session.takes_files:
            self._button.props.pop("data-refused", None)
        else:
            self._button.props["data-refused"] = "true"
        switch(self._button, "agk-refused", on=not self._session.takes_files)

    def take(self) -> tuple[Attachment, ...]:
        """Empty the list for a message that is sent.

        Returns:
            The files.
        """
        files = tuple(self._files)
        self._files.clear()
        self._problems.clear()
        self._draw()
        return files

    def put(self, files: Iterable[Attachment], problem: str = "") -> None:
        """Put files into the message box again.

        Args:
            files: The files. They stand before those that the user added meanwhile.
            problem: Why they were not sent.
        """
        self._files[:0] = files
        self._problems = [problem] if problem else []
        self._draw()

    def _expect(self, event: GenericEventArguments) -> None:
        """Hold the message back until the browser has sent the files."""
        self._begin()
        self._loading += int(event.args)
        self._draw()

    def _lose(self, event: GenericEventArguments) -> None:
        """Go on after a broken upload."""
        self._loading = max(0, self._loading - int(event.args))
        self._draw()

    async def _take(self, event: UploadEventArguments) -> None:
        """Add a file that the browser has sent, unless the chat does not take it."""
        file = event.file
        count = len(self._files) + 1
        try:
            reason = self._session.file_refusal(
                file.name, file.content_type, file.size(), count=count
            )
            if reason:
                raise AttachmentError(reason)
            data = await file.read()
            count = len(self._files) + 1
            added = self._session.attach(
                file.name, data, file.content_type, count=count
            )
            self._files.append(added)
        except AttachmentError as error:
            self._add_problem(str(error))
        finally:
            self._loading = max(0, self._loading - 1)
            self._draw()

    def _refuse(self, event: GenericEventArguments) -> None:
        """Say why the browser did not send a file."""
        self._begin()
        for file in event.args:
            name, size = str(file["name"]), int(file["size"])
            reason = self._session.file_refusal(name, str(file["type"]), size)
            self._add_problem(reason)
        self._draw()

    def _say_refused(self) -> None:
        """Say that the agent takes no files."""
        self._problems = [self._labels.files_unsupported]
        self._draw()

    def _begin(self) -> None:
        """Forget the problems of the files before these.

        The browser reports the refused and the accepted files of one drop in two events.
        """
        now = time.monotonic()
        if now - self._problems_since > 1:
            self._problems.clear()
        self._problems_since = now

    def _add_problem(self, reason: str) -> None:
        """Keep a reason, once for all files that it holds for."""
        if reason and reason not in self._problems:
            self._problems.append(reason)

    def _remove(self, file: Attachment) -> None:
        """Take a file away. Two equal files are two entries, so compare the object."""
        self._files = [other for other in self._files if other is not file]
        self._problems.clear()
        self._draw()

    def _draw(self) -> None:
        """Show the files and the problems as they are now."""
        self._problem.set_text("\n".join(self._problems))
        self._list.clear()
        if self._files:
            with self._list:
                draw_files(
                    self._files,
                    name=self._labels.attachments,
                    on_remove=self._remove,
                    remove_label=self._labels.remove_file,
                )
        self._on_change()
