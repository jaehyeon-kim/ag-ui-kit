"""The screens over the chat: the conversations that it keeps, and the agents to choose from."""

from collections.abc import Awaitable, Callable
from datetime import timedelta
from functools import partial

from textual import on
from textual.app import ComposeResult
from textual.containers import HorizontalGroup, VerticalGroup
from textual.content import Content
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Button, Footer, Input, OptionList, Static
from textual.widgets._footer import FooterKey
from textual.widgets.option_list import Option
from textual.worker import Worker

from ag_ui_kit.client import ChatSession
from ag_ui_kit.client.errors import StoreError
from ag_ui_kit.client.export import Form, save_new
from ag_ui_kit.client.labels import fill
from ag_ui_kit.client.store import Conversation
from ag_ui_kit.config import OLD_DAYS
from ag_ui_kit.terminal.text import content, plain

_PAGE = 30
"""How many conversations the list shows at first, and how many "Show more" adds."""

Do = Callable[[Awaitable[object]], None]
"""Follows work of the session in the background, and shows an error."""


class KeyLine(Footer):
    """The keys with their names. A narrow window leaves out whole ones, but never the last."""

    async def recompose(self) -> None:
        """Draw the keys that work now, as far as there is room."""
        await super().recompose()
        self._fit()

    def on_resize(self) -> None:
        """Choose again when the window gets another size."""
        self._fit()

    def _fit(self) -> None:
        keys = list(self.query(FooterKey))
        room = self.size.width - sum(key.render().cell_len for key in keys[-1:])
        for key in keys[:-1]:
            room -= key.render().cell_len
            key.display = room >= 0


class AgentScreen(ModalScreen[None]):
    """The agents that the user chooses from."""

    def __init__(self, session: ChatSession, do: Do) -> None:
        """
        Prepare the list.

        Args:
            session (ChatSession): The chat, which knows its agents.
            do (Do): Follows work of the session.
        """
        super().__init__(classes="over")
        self._session = session
        self._do = do
        self._bindings.bind("escape", "dismiss", plain(session.labels.back))

    def compose(self) -> ComposeResult:
        """
        Draw a line for each agent.

        Yields:
            Widget: The title, the list and the keys.
        """
        yield Static(content(self._session.labels.agent), classes="over-title")
        names = self._session.agent_names
        yield OptionList(*[content(name) for name in names], markup=False, compact=True)
        yield KeyLine()

    def on_mount(self) -> None:
        """Choose the line of the open agent."""
        lines = self.query_one(OptionList)
        lines.highlighted = self._session.agent_names.index(self._session.agent_name)

    @on(OptionList.OptionSelected)
    def _choose(self, event: OptionList.OptionSelected) -> None:
        if not self.is_current:
            # A second key can come before the list is gone
            return
        name = self._session.agent_names[event.option_index]
        self.dismiss()
        if name != self._session.agent_name:
            self._do(self._session.choose_agent(name))


class _Choice(Button):
    """An answer to a question about a conversation."""

    def __init__(
        self, text: str, act: Callable[[], None] | None = None, *, danger: bool = False
    ) -> None:
        super().__init__(content(text), compact=True)
        self.act = act
        self.set_class(danger, "-danger")


class HistoryScreen(ModalScreen[None]):
    """The conversations of one user, with a line for each."""

    def __init__(self, session: ChatSession, do: Do) -> None:
        """
        Prepare the list. It is read when the screen opens.

        Args:
            session (ChatSession): The chat, which keeps its conversations.
            do (Do): Follows work of the session.
        """
        super().__init__(classes="over")
        self._session = session
        self._labels = session.labels
        self._do = do
        self._limit = _PAGE
        self._search = ""
        self._found: list[Conversation] = []
        for key, action, text in (
            ("n", "start_new", self._labels.new_conversation),
            ("slash", "search", self._labels.search),
            ("r", "rename", self._labels.rename),
            ("d,delete", "delete", self._labels.delete),
            ("p", "pin(True)", self._labels.pin),
            ("p", "pin(False)", self._labels.unpin),
            ("e", "export", self._labels.save),
            ("D", "delete_many", self._labels.delete_many),
            ("escape", "end_change", self._labels.cancel),
            ("escape", "dismiss", self._labels.close_conversations),
        ):
            self._bindings.bind(key, action, plain(text))

    def compose(self) -> ComposeResult:
        """
        Draw the empty list.

        Yields:
            Widget: The title, the list, the place for a change and the keys.
        """
        yield Static(content(self._labels.conversations), classes="over-title")
        yield Static(classes="over-note")
        yield OptionList(markup=False, compact=True)
        yield VerticalGroup(id="change")
        yield KeyLine()

    async def on_mount(self) -> None:
        """Read the list, and choose the line of the open conversation."""
        await self.read()
        lines = self.query_one(OptionList)
        ids = [conversation.id for conversation in self._found]
        if self._session.thread_id in ids:
            lines.highlighted = ids.index(self._session.thread_id)
        lines.focus()

    def follow(self) -> None:
        """Read the list again in the background, after a change of the chat."""
        # Not a coroutine, which nothing would await when the next change comes first
        _: Worker[None] = self.run_worker(self.read, exclusive=True)
        self.refresh_bindings()

    async def read(self) -> None:
        """Read the list, and keep the chosen line."""
        note = ""
        try:
            found = await self._session.list_conversations(
                limit=self._limit + 1, search=self._search
            )
        except StoreError as error:
            found, note = [], str(error)
        if not self.is_attached:
            return
        if not found:
            none = self._labels.no_conversations
            note = note or (
                self._labels.no_conversation_found if self._search else none
            )
        more = len(found) > self._limit
        lines = self.query_one(OptionList)
        before = self._chosen()
        place = lines.highlighted or 0
        self._found = found[: self._limit]
        options = [Option(self._line(entry)) for entry in self._found]
        if more:
            options.append(Option(content(self._labels.more_conversations)))
        lines.set_options(options)
        ids = [entry.id for entry in self._found]
        if before is not None and before.id in ids:
            place = ids.index(before.id)
        lines.highlighted = min(place, len(options) - 1) if options else None
        line = self.query_one(".over-note", Static)
        line.update(content(note))
        line.display = bool(note)
        # The words stay in the title, so that nobody takes the found ones for all
        words = [self._labels.conversations, self._search]
        title = " · ".join(word for word in words if word)
        self.query_one(".over-title", Static).update(content(title))
        self.refresh_bindings()

    def _line(self, entry: Conversation) -> Content:
        """One conversation: a sign for the open one, the title, the agent and the time."""
        names = self._session.agent_names
        parts = [f"{entry.updated_at.astimezone():%Y-%m-%d %H:%M}"]
        if len(names) > 1:
            parts.insert(0, plain(entry.agent or names[0]))
        state = {
            "running": self._labels.conversation_running,
            "waiting": self._labels.conversation_waiting,
        }.get(entry.status)
        if state is not None:
            parts.append(plain(state))
        if entry.pinned:
            parts.append(plain(self._labels.pinned))
        sign = "• " if entry.id == self._session.thread_id else "  "
        title = " ".join(plain(entry.title).split())
        return Content.assemble(sign, title, ("  " + " · ".join(parts), "$text-muted"))

    def _chosen(self) -> Conversation | None:
        """The conversation of the chosen line."""
        place = self.query_one(OptionList).highlighted
        if place is None or place >= len(self._found):
            return None
        return self._found[place]

    @property
    def _is_changing(self) -> bool:
        return bool(self.query_one("#change").children)

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """
        Offer an action in the footer only while it does something.

        Args:
            action (str): The name of the action.
            parameters (tuple[object, ...]): Its parameters.

        Returns:
            bool | None: Whether the action can run now.
        """
        if not self.is_mounted:
            return True
        if action == "end_change":
            return self._is_changing
        own = [
            "start_new",
            "search",
            "rename",
            "delete",
            "pin",
            "export",
            "delete_many",
            "dismiss",
        ]
        if action not in own:
            return True
        if self._is_changing:
            return False
        if action in ("dismiss", "start_new"):
            return True
        if action == "search":
            return bool(self._found or self._search)
        if action == "delete_many":
            # A run would save its conversation again
            return any(entry.status != "running" for entry in self._found)
        chosen = self._chosen()
        if chosen is None:
            return False
        if action == "pin":
            return chosen.pinned is not parameters[0]
        return action != "delete" or chosen.status != "running"

    @on(OptionList.OptionHighlighted)
    def _follow_choice(self) -> None:
        self.refresh_bindings()

    @on(OptionList.OptionSelected)
    async def _open(self, event: OptionList.OptionSelected) -> None:
        """Open a conversation, unless it is the open one, or show more of them."""
        if self._is_changing or not self.is_current:
            return
        if event.option_index >= len(self._found):
            self._limit += _PAGE
            await self.read()
            return
        chosen = self._found[event.option_index]
        self.dismiss()
        if chosen.id != self._session.thread_id:
            self._do(self._session.open(chosen.id))

    def action_start_new(self) -> None:
        """Start a new conversation."""
        if self.is_current:
            self.dismiss()
            self._do(self._session.new())

    async def action_end_change(self) -> None:
        """Leave a conversation as it is, or show all again after a search."""
        if self.query("#search"):
            self._look_for("")
        await self._end_change()

    async def action_search(self) -> None:
        """Ask for words, and show what fits while the user types."""
        box = Input(self._search, id="search", compact=True)
        await self._ask(self._labels.search_conversations, box)

    @on(Input.Changed, "#search")
    def _search_changed(self, event: Input.Changed) -> None:
        event.stop()
        self._look_for(event.value)

    def _look_for(self, search: str) -> None:
        """Show the conversations with these words, from the first page on."""
        if search.strip() != self._search:
            self._search, self._limit = search.strip(), _PAGE
            self.follow()

    def action_pin(self, pinned: bool) -> None:
        """
        Keep the chosen conversation at the top, or let go of it.

        Args:
            pinned (bool): Whether it stays there.
        """
        if chosen := self._chosen():
            self._do(self._session.pin(chosen.id, pinned))

    async def action_export(self) -> None:
        """Ask for the form of the file."""
        if chosen := self._chosen():
            labels = self._labels

            def save(form: Form) -> None:
                self._do(self._export(chosen.id, form))

            await self._ask(
                chosen.title,
                _Choice(labels.export_markdown, partial(save, "markdown")),
                _Choice(labels.export_json, partial(save, "json")),
                _Choice(labels.cancel),
            )

    async def _export(self, conversation_id: str, form: Form) -> None:
        """Write a conversation into the current folder."""
        export = await self._session.export(conversation_id, form)
        try:
            path = save_new(export.name, export.text)
        except OSError as error:
            text = fill(self._labels.not_exported, reason=str(error))
            self.app.notify(plain(text), severity="warning", markup=False)
            return
        text = fill(self._labels.exported, file=str(path))
        self.app.notify(plain(text), markup=False)

    async def action_delete_many(self) -> None:
        """Ask which conversations to delete, because nothing brings them back."""
        labels = self._labels

        def delete(older_than: timedelta | None) -> None:
            self._do(self._session.delete_all(older_than=older_than))

        await self._ask(
            fill(labels.delete_many_question, days=str(OLD_DAYS)),
            _Choice(labels.cancel),
            _Choice(
                labels.delete_old,
                partial(delete, timedelta(days=OLD_DAYS)),
                danger=True,
            ),
            _Choice(labels.delete_all, partial(delete, None), danger=True),
        )

    async def action_rename(self) -> None:
        """Ask for another title of the chosen conversation."""
        if chosen := self._chosen():
            box = Input(chosen.title, name=chosen.id, compact=True)
            await self._ask(self._labels.rename, box)

    async def action_delete(self) -> None:
        """Ask before a conversation is deleted, because nothing brings it back."""
        if chosen := self._chosen():
            question = fill(self._labels.delete_question, title=chosen.title)
            key = chosen.id

            def delete() -> None:
                self._do(self._session.delete(key))

            yes = _Choice(self._labels.delete, delete, danger=True)
            await self._ask(question, _Choice(self._labels.cancel), yes)

    async def _ask(self, text: str, *controls: Widget) -> None:
        """Show a question below the list, and go to its first control."""
        place = self.query_one("#change")
        line = HorizontalGroup(*controls)
        await place.mount_all([Static(content(text), classes="over-question"), line])
        self.query_one(OptionList).disabled = True
        controls[0].focus()
        self.refresh_bindings()

    async def _end_change(self) -> None:
        await self.query_one("#change").remove_children()
        lines = self.query_one(OptionList)
        lines.disabled = False
        lines.focus()
        self.refresh_bindings()

    @on(Input.Submitted)
    async def _rename(self, event: Input.Submitted) -> None:
        event.stop()
        title = event.value.strip()
        if title and event.input.id != "search":
            self._do(self._session.rename(event.input.name or "", title))
        await self._end_change()

    @on(Button.Pressed)
    async def _answer(self, event: Button.Pressed) -> None:
        event.stop()
        if isinstance(event.button, _Choice) and event.button.act is not None:
            event.button.act()
        await self._end_change()
