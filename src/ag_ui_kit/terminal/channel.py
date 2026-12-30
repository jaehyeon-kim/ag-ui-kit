"""The terminal channel: draws the items of a chat as widgets and updates them in place."""

import copy
import logging
from collections.abc import Awaitable, Callable, Sequence
from typing import Any, ClassVar, Literal

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import VerticalGroup, VerticalScroll
from textual.content import Content
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Button, Input, Static, TextArea
from textual.widgets.markdown import MarkdownStream

from ag_ui_kit.channels import Channel, ChannelCapabilities, Interaction
from ag_ui_kit.client import ChatSession
from ag_ui_kit.client.items import (
    ApprovalItem,
    Item,
    MessageItem,
    NoticeItem,
    ReasoningItem,
    SubagentItem,
    ToolGroup,
    ToolItem,
)
from ag_ui_kit.client.kept import Kept
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.session import Status
from ag_ui_kit.client.tools import as_text
from ag_ui_kit.models import Card, Fields
from ag_ui_kit.terminal.box import EditBox, MessageBox, file_lines
from ag_ui_kit.terminal.cards import (
    CardBoxes,
    CardButton,
    CardControl,
    SafeMarkdown,
    card_values,
    copy_text,
    draw_card,
    keep_card,
)
from ag_ui_kit.terminal.text import clock, content, plain

_log = logging.getLogger("ag_ui_kit.terminal")

# Each status has its own sign, so the colour is not the only difference
_TOOL_SIGNS = {
    "running": ("•", "$text-muted"),
    "waiting": ("?", "$text-warning"),
    "done": ("✓", "$text-success"),
    "denied": ("⊘", "$text-muted"),
    "failed": ("!", "$text-error bold"),
}
_LONGEST_DETAIL = 2000
"""How many characters of the arguments or the result an open tool call shows."""


class Conversation(VerticalScroll):
    """The part of the screen that holds the items of the chat."""

    # An anchored view scrolls above its first item while the items are shorter than it
    DEFAULT_CSS = """
    Conversation > .items { min-height: 100%; }
    """

    class StatusChanged(Message):
        """The chat became idle, running or waiting, or its suggestions changed."""

        def __init__(
            self,
            status: Status,
            suggestions: Sequence[str],
            *,
            is_in_card: bool = False,
        ) -> None:
            """
            Hold the new status.

            Args:
                status (Status): What the chat does now.
                suggestions (Sequence[str]): The messages to offer.
                is_in_card (bool): Whether only a button of a card runs its function.
            """
            super().__init__()
            self.status = status
            self.is_in_card = is_in_card
            self.suggestions = list(suggestions)

    class Asked(Message):
        """The user asked for something that the session does."""

        def __init__(self, work: Callable[[], Awaitable[None]]) -> None:
            """
            Hold what to do.

            Args:
                work (Callable[[], Awaitable[None]]): Calls the session.
            """
            super().__init__()
            self.work = work

    class Branched(Message):
        """The user wants to go on from a message in a new conversation."""

        def __init__(self, item: MessageItem) -> None:
            """
            Hold the message.

            Args:
                item (MessageItem): The message.
            """
            super().__init__()
            self.item = item

    def __init__(self, welcome: Callable[[], Widget], *, id: str | None = None) -> None:
        """
        Prepare the place of the items.

        Args:
            welcome (Callable[[], Widget]): Draws what an empty chat shows.
            id (str | None): The id of the widget, for CSS.
        """
        super().__init__(id=id)
        self.items = VerticalGroup(classes="items")
        self._welcome = welcome
        self._was_behind = False

    def compose(self) -> ComposeResult:
        """
        Hold the items, and the greeting that the first item hides.

        Yields:
            Widget: The group of the items.
        """
        with self.items, VerticalGroup(classes="empty"):
            yield self._welcome()

    @property
    def is_behind(self) -> bool:
        """Whether newer lines stand below what the user sees."""
        return self.max_scroll_y - self.scroll_y > 1

    def on_resize(self) -> None:
        """Stay at the end, which Textual looks for with the size before the change."""
        if self.is_anchored and not self._anchor_released:
            self.scroll_end(animate=False)

    def watch_scroll_y(self, old_value: float, new_value: float) -> None:
        """
        Offer the way to the newest message once the user scrolled away from it.

        Args:
            old_value (float): The first line before.
            new_value (float): The first line now.
        """
        super().watch_scroll_y(old_value, new_value)
        if self.is_behind != self._was_behind:
            self._was_behind = self.is_behind
            self.app.refresh_bindings()


class FoldLine(Static, can_focus=True):
    """One line that opens and closes what belongs to it."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("enter,space", "fold", show=False)]

    class Toggled(Message):
        """The user opened or closed the line."""

        def __init__(self, line: "FoldLine") -> None:
            """
            Hold the line.

            Args:
                line (FoldLine): The line.
            """
            super().__init__()
            self.line = line

    def __init__(self, *, classes: str = "item-line") -> None:
        """
        Prepare the line. `write` gives it a text.

        Args:
            classes (str): The classes of the widget, for CSS.
        """
        super().__init__(classes=classes)
        self.is_open = False
        self._text = Content("")

    def write(self, text: Content, *, opens: bool = True) -> None:
        """
        Show a text.

        Args:
            text (Content): The text.
            opens (bool): Whether there is something to open.
        """
        self._text = text
        self.can_focus = opens
        sign = (" ▾" if self.is_open else " ▸") if opens else ""
        self.update(text + Content(sign))

    def on_click(self) -> None:
        """Open or close with the mouse."""
        self.action_fold()

    def action_fold(self) -> None:
        """Open what is closed, and close what is open."""
        if self.can_focus:
            self.is_open = not self.is_open
            self.write(self._text)
            self.post_message(self.Toggled(self))


class RetryButton(Button):
    """Starts a broken run again."""


class CommentBox(Input):
    """Asks what was wrong with an answer."""

    class Closed(Message):
        """The user has nothing to say about it."""

    def __init__(self, labels: Labels) -> None:
        """
        Prepare the empty box.

        Args:
            labels (Labels): The texts of the interface.
        """
        super().__init__(
            placeholder=plain(labels.rating_comment),
            compact=True,
            classes="comment-box",
        )
        self._bindings.bind("escape", "close", plain(labels.cancel))

    def action_close(self) -> None:
        """Leave the rating without a comment."""
        self.post_message(self.Closed())


class ItemView(VerticalGroup):
    """One item of the chat on the screen."""

    def __init__(
        self, item: Item, session: ChatSession, components: ComponentRegistry
    ) -> None:
        """
        Prepare the place of an item. `show` draws it.

        Args:
            item (Item): The item of the chat.
            session (ChatSession): The chat, with its texts.
            components (ComponentRegistry): The Textual widgets to draw in place of cards.
        """
        super().__init__(classes=f"item {item.kind}")
        self.item = item
        self.session = session
        self.labels = session.labels
        self._components = components
        self._drawn: Any = None
        self._stream: MarkdownStream | None = None
        self._line: FoldLine | None = None
        self.has_time = False
        """Whether a message shows when it was written."""

    def _time_line(self) -> list[Static]:
        """Draw the time of a message, if the application wants it."""
        item = self.item
        if not self.has_time or not isinstance(item, MessageItem) or item.time is None:
            return []
        return [Static(content(clock(item.time)), classes="time")]

    async def show(self) -> None:
        """
        Draw the item, or draw it again after a change.

        A redraw replaces the widgets, so it is left out when nothing visible changed.
        The text in a box of a card then stays as the user typed it.
        """
        await self.end_stream()
        item = self.item
        native = self._components.find(item.kind, item.name)
        # The chat changes the data of an item in place, and a function of the application
        # can do so with its card, so what is compared is a copy
        look = copy.deepcopy((_look(item), item.card, item.data if native else None))
        if self._drawn == look:
            return
        self._drawn = look
        self.set_class(getattr(item, "status", "") == "open", "-open")
        self.set_class(getattr(item, "level", "") == "error", "-error")
        kept, focused = keep_card(self), self._focused_control()
        widgets = self._widgets(kept)
        async with self.batch():
            await self.remove_children()
            await self.mount_all(widgets)
        if focused is not None:
            self._focus_again(*focused)

    def _focused_control(self) -> tuple[str, Any] | None:
        """Tell which control of the card has the focus, and where in it the cursor is."""
        control = self.screen.focused if self.is_attached else None
        if control is None or self not in control.ancestors:
            return None
        place: Any = None
        if isinstance(control, CardBoxes):
            place = control.highlighted
        elif isinstance(control, Input):
            place = control.cursor_position
        elif isinstance(control, TextArea):
            place = control.cursor_location
        return _control_id(control), place

    def _focus_again(self, name: str, place: Any) -> None:
        """Go to the same control of the card that took the place of another one."""
        for control in self.query("CardButton, .card-field"):
            if name and _control_id(control) == name:
                if isinstance(control, CardBoxes):
                    control.highlighted = place
                elif isinstance(control, Input):
                    # The next key would replace a text that is selected
                    control.select_on_focus = False
                    if isinstance(place, int):
                        control.cursor_position = place
                elif isinstance(control, TextArea) and isinstance(place, tuple):
                    # A place of another type is from before the agent changed `multiline`
                    control.move_cursor(place)
                control.focus(scroll_visible=False)
                return

    async def add_text(self, delta: str) -> None:
        """
        Add streamed text.

        Args:
            delta (str): The new text.
        """
        if self._stream is None:
            markdown = self.query_one(SafeMarkdown)
            self._stream = SafeMarkdown.get_stream(markdown)
        await self._stream.write(plain(delta))
        # What `show` drew last is now older than the text on the screen
        self._drawn = None

    async def end_stream(self) -> None:
        """Write the text that still waits in the stream."""
        if self._stream is not None:
            stream, self._stream = self._stream, None
            await stream.stop()

    def _shows(self, text: str) -> bool:
        """Whether this whole text is on the screen already."""
        return any(m.source == plain(text) for m in self.query(SafeMarkdown))

    def _widgets(self, kept: Kept) -> list[Widget]:
        """Draw the item, with what the user typed into its card before."""
        item, labels = self.item, self.labels
        widgets: list[Widget] = []
        native = self._native()
        if isinstance(item, MessageItem):
            lines = [Static(content(item.text))] if item.text else []
            lines += file_lines(item.attachments)
            widgets += [*self._time_line(), VerticalGroup(*lines, classes="said")]
        elif isinstance(item, ToolItem):
            widgets.append(Static(_tool_line(item, labels), classes="item-line"))
            if item.status == "failed" and item.text:
                widgets.append(Static(content(item.text), classes="reason"))
        elif isinstance(item, NoticeItem):
            sign = "! " if item.level == "error" else ""
            widgets.append(Static(content(f"{sign}{item.text}")))
            if item.retry:
                widgets.append(RetryButton(content(labels.try_again), compact=True))
        if native is not None:
            widgets.append(native)
            if isinstance(item, ApprovalItem):
                widgets.append(self._card(item.controls, kept))
        elif item.card is not None:
            widgets.append(self._card(item.card, kept))
        return widgets

    def _card(self, card: Card, kept: Kept) -> Widget:
        return draw_card(
            card,
            self.labels,
            components=self._components,
            media=self.session.media,
            before=kept,
        )

    def _native(self) -> Widget | None:
        """Draw an item with the application's own function, if it has one."""
        item = self.item
        try:
            widget = self._components.draw(item)
            if widget is not None and not isinstance(widget, Widget):
                kind = type(widget).__name__
                raise TypeError(f"it returned {kind} and not a Textual widget")
        except Exception:  # noqa: BLE001 - code of the application
            # The card, or the line of the item, takes its place
            _log.exception("the component for %s %r failed", item.kind, item.name)
            return None
        return widget


class AnswerView(ItemView, can_focus=True):
    """An answer of the agent, with a key for each thing that the user can do with it."""

    item: MessageItem

    def __init__(
        self, item: MessageItem, session: ChatSession, components: ComponentRegistry
    ) -> None:
        """
        Prepare the place of an answer, and its keys.

        Args:
            item (MessageItem): The answer.
            session (ChatSession): The chat, with its texts and actions.
            components (ComponentRegistry): Not used, because an answer is a text.
        """
        super().__init__(item, session, components)
        labels, bind = session.labels, self._bindings.bind
        bind("c", "copy_answer", labels.copy)
        bind("r", "answer_again", labels.regenerate)
        bind("plus", "rate('up')", labels.good_answer, key_display="+")
        bind("minus", "rate('down')", labels.bad_answer, key_display="-")
        bind("b", "branch", labels.branch)
        for number, label in enumerate(session.message_actions, start=1):
            bind(str(number), f"run_own({number - 1})", label)

    async def show(self) -> None:
        """Draw the text, unless the stream has written it, and what stands below it."""
        await self.end_stream()
        if not self._shows(self.item.text):
            await self.remove_children(SafeMarkdown)
            await self.mount(SafeMarkdown(self.item.text, self.labels), before=0)
        if not self.query(".time"):
            await self.mount_all(self._time_line(), before=0)
        await self.remove_children(".rating, .usage")
        lines = []
        if self.item.rating is not None:
            good = self.item.rating == "up"
            text = self.labels.good_answer if good else self.labels.bad_answer
            if self.item.comment:
                text = f"{text}: {self.item.comment}"
            lines.append(Static(content(text), classes="rating"))
        if self.session.show_usage and self.item.usage is not None:
            count = self.labels.usage(self.item.usage)
            line = fill(self.labels.tokens, count=count)
            lines.append(Static(content(line), classes="usage"))
        await self.mount_all(lines, after=self.query_one(SafeMarkdown))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """
        Offer an action only while it does something.

        Args:
            action (str): The name of the action.
            parameters (tuple[object, ...]): Its parameters.

        Returns:
            bool | None: Whether the action can run now.
        """
        if action == "copy_answer":
            return self.item.done
        if action == "rate" and self.session.on_rating is None:
            return False
        if action == "branch":
            return self.session.can_branch(self.item)
        if action in ("answer_again", "rate", "run_own"):
            return self.session.can_act_on(self.item)
        return True

    def action_copy_answer(self) -> None:
        """Copy the answer as Markdown."""
        copy_text(self.app, self.item.text, self.labels.copied)

    def action_answer_again(self) -> None:
        """Ask the agent for another answer."""
        self.post_message(
            Conversation.Asked(lambda: self.session.regenerate(self.item.id))
        )

    def action_branch(self) -> None:
        """Go on from this answer in a new conversation."""
        self.post_message(Conversation.Branched(self.item))

    async def action_rate(self, rating: Literal["up", "down"]) -> None:
        """
        Rate the answer, or take the same rating back.

        Args:
            rating (Literal["up", "down"]): What the user thinks of it.
        """
        new = None if self.item.rating == rating else rating
        self.post_message(
            Conversation.Asked(lambda: self.session.rate(self.item.id, new))
        )
        await self.remove_children(CommentBox)
        if new == "down":
            box = CommentBox(self.labels)
            await self.mount(box)
            box.focus()

    @on(Input.Submitted)
    async def _comment(self, event: Input.Submitted) -> None:
        event.stop()
        if not self.query(CommentBox):
            # A second Enter
            return
        await self._end_comment()
        if text := event.value.strip():
            self.post_message(
                Conversation.Asked(
                    lambda: self.session.rate(self.item.id, "down", text)
                )
            )

    @on(CommentBox.Closed)
    async def _end_comment(self) -> None:
        self.focus()
        await self.remove_children(CommentBox)

    def action_run_own(self, number: int) -> None:
        """
        Run an action of the application.

        Args:
            number (int): Its place in `message_actions`.
        """
        label = list(self.session.message_actions)[number]
        self.post_message(
            Conversation.Asked(
                lambda: self.session.run_message_action(label, self.item.id)
            )
        )


class SaidView(ItemView, can_focus=True):
    """A message of the user, which can be changed."""

    item: MessageItem

    def __init__(
        self, item: MessageItem, session: ChatSession, components: ComponentRegistry
    ) -> None:
        """
        Prepare the place of a message, and its key.

        Args:
            item (MessageItem): The message.
            session (ChatSession): The chat, with its texts.
            components (ComponentRegistry): The Textual widgets to draw in place of cards.
        """
        super().__init__(item, session, components)
        self._bindings.bind("enter", "edit", plain(session.labels.edit))
        self._bindings.bind("b", "branch", plain(session.labels.branch))
        self._bindings.bind("ctrl+b", "app.to_own_message", show=False)

    def action_branch(self) -> None:
        """Go on from before this message in a new conversation, with it in the box."""
        self.post_message(Conversation.Branched(self.item))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """
        Offer to change the message only while the agent does not work.

        Args:
            action (str): The name of the action.
            parameters (tuple[object, ...]): Its parameters.

        Returns:
            bool | None: Whether the action can run now.
        """
        if action == "edit":
            return self.session.can_edit(self.item) and not self.query(EditBox)
        if action == "branch":
            return self.session.can_branch(self.item) and not self.query(EditBox)
        return True

    async def action_edit(self) -> None:
        """Put a box in place of the message, and say what a change removes."""
        box = EditBox(self.item.text, self.labels)
        note = Static(content(self.labels.edit_note), classes="edit-note")
        self.query_one(".said").display = False
        await self.mount_all([box, note])
        box.focus()

    @on(EditBox.Cancelled)
    async def _leave(self, event: EditBox.Cancelled) -> None:
        event.stop()
        await self._end_edit()
        self.focus()

    @on(MessageBox.Submitted)
    async def _save(self, event: MessageBox.Submitted) -> None:
        event.stop()
        boxes = self.query(EditBox)
        if not boxes:
            # A second key can come before the box is gone
            return
        text = boxes.first().text
        if text.strip() and self.session.can_edit(self.item):
            await self._end_edit()
        # Otherwise the session says why not, and the text stays in its box
        self.post_message(
            Conversation.Asked(lambda: self.session.edit(self.item.id, text))
        )

    async def _end_edit(self) -> None:
        await self.remove_children("EditBox, .edit-note")
        self.query_one(".said").display = True


class FoldView(ItemView):
    """A tool call without a card, or reasoning: one line that opens."""

    async def show(self) -> None:
        """Draw the line, and what it holds when it is open."""
        await self.end_stream()
        if self._line is None:
            self._line = FoldLine()
            await self.mount(self._line)
        self._write_line(self._line)
        look = (_look(self.item), self._line.is_open)
        if self._drawn == look:
            return
        self._drawn = look
        body = self._body() if self._line.is_open else []
        if isinstance(self.item, ToolItem) and self.item.status == "failed":
            body.insert(0, Static(content(self.item.text), classes="reason"))
        async with self.batch():
            await self.remove_children(".reason, .fold-body")
            await self.mount_all(body)

    async def add_text(self, delta: str) -> None:
        """
        Add streamed text of reasoning, which only an open line shows.

        Args:
            delta (str): The new text.
        """
        if self.query(SafeMarkdown):
            await super().add_text(delta)
        elif self._line is not None and not self._line.can_focus:
            self._write_line(self._line)

    @on(FoldLine.Toggled)
    async def _toggle(self, event: FoldLine.Toggled) -> None:
        event.stop()
        await self.show()

    def _write_line(self, line: FoldLine) -> None:
        item = self.item
        if isinstance(item, ToolItem):
            # The question about a call that waits shows the arguments already
            opens = item.status in ("done", "denied", "failed")
            line.write(_tool_line(item, self.labels), opens=opens)
        elif isinstance(item, ReasoningItem):
            text = Content(f"• {plain(self.labels.reasoning(item))}")
            line.write(text, opens=bool(item.text.strip()))

    def _body(self) -> list[Widget]:
        item, labels = self.item, self.labels
        if isinstance(item, ReasoningItem):
            return [SafeMarkdown(item.text, labels).add_class("fold-body")]
        assert isinstance(item, ToolItem)
        details = {labels.tool_function: item.name}
        if item.arguments:
            details[labels.tool_arguments] = _shortened(as_text(item.arguments))
        if item.status != "failed" and item.text:
            details[labels.tool_result] = _shortened(item.text)
        elif item.status == "failed" and item.data is not None:
            # The reason stands above it already
            details[labels.tool_result] = _shortened(as_text(item.data))
        card = Card(widgets=[Fields.from_mapping(details)])
        return [draw_card(card, labels).add_class("fold-body")]


class GroupLine(FoldLine):
    """The line above two or more tool calls in a row, which hides them until it opens."""

    def __init__(self) -> None:
        """Prepare the line. `hold` gives it its calls."""
        super().__init__(classes="item item-line tool-group")
        self._members: list[ItemView] = []

    def hold(self, group: ToolGroup, members: list[ItemView], labels: Labels) -> None:
        """
        Show how many calls there are, and take them under the line.

        Args:
            group (ToolGroup): The calls.
            members (list[ItemView]): Their places on the screen.
            labels (Labels): The texts of the interface.
        """
        for view in self._members:
            if view not in members:
                _release(view)
        self._members = members
        status = "running" if group.running else "failed" if group.failed else "done"
        word = labels.tool_status[status] if status == "running" else ""
        self.write(_status_line(status, labels.tool_group(group), word))
        self._place()

    def action_fold(self) -> None:
        """Show or hide the calls."""
        super().action_fold()
        self._place()

    def _place(self) -> None:
        self.set_class(self.is_open, "-open")
        for view in self._members:
            view.display = self.is_open
            view.add_class("-grouped")
            view.set_class(view is self._members[-1], "-last")

    async def dissolve(self) -> None:
        """Remove the line, and show its calls on their own."""
        for view in self._members:
            _release(view)
        await self.remove()


class SubagentView(ItemView):
    """A sub-agent: one line with what it does now, which opens to its work."""

    item: SubagentItem

    def __init__(
        self, item: SubagentItem, session: ChatSession, components: ComponentRegistry
    ) -> None:
        """
        Prepare the place of a sub-agent.

        Args:
            item (SubagentItem): The sub-agent.
            session (ChatSession): The chat, with its texts.
            components (ComponentRegistry): Not used, because a sub-agent has no card.
        """
        super().__init__(item, session, components)
        self.work = VerticalGroup(classes="work")
        """The place of its items."""
        self._head = FoldLine()
        self._head.is_open = True
        self._about = Static(classes="about")
        self._reason = Static(classes="reason")
        # A line that the user has opened or closed stays so
        self._is_chosen = False

    def compose(self) -> ComposeResult:
        """
        Put the work below the line.

        Yields:
            Widget: The line, the description, the reason of a failure and the work.
        """
        yield self._head
        yield self._about
        yield self._reason
        yield self.work

    async def show(self) -> None:
        """Show what the sub-agent does now. Its work closes once it is done."""
        if not self._is_chosen:
            self._head.is_open = self.item.status != "done"
        self._place()

    @on(FoldLine.Toggled)
    def _toggle(self, event: FoldLine.Toggled) -> None:
        # The lines of its work report here too
        if event.line is self._head:
            event.stop()
            self._is_chosen = True
            self._place()

    def _place(self) -> None:
        item = self.item
        has_work = bool(self.work.children)
        text = _status_line(item.status, self.labels.subagent_line(item), "")
        self._head.write(text, opens=has_work or bool(item.description or item.text))
        for line, words in ((self._about, item.description), (self._reason, item.text)):
            line.update(content(words))
            line.display = self._head.is_open and bool(words)
        self.work.display = self._head.is_open and has_work


class TerminalChannel(Channel):
    """Draws a chat in a Textual app. The app mounts `view` and passes its clicks on."""

    capabilities = ChannelCapabilities(streams=True, edits=True)

    def __init__(
        self,
        session: ChatSession,
        components: ComponentRegistry | None = None,
        *,
        welcome: Callable[[], Widget] | None = None,
        times: bool = False,
    ) -> None:
        """
        Prepare the view of a chat.

        Args:
            session (ChatSession): The chat to draw.
            components (ComponentRegistry | None): Functions that return a Textual widget
                in place of a card.
            welcome (Callable[[], Widget] | None): Draws what an empty chat shows, in
                place of the greeting.
            times (bool): Whether each message shows when it was written.
        """
        self.session = session
        self.components = components or ComponentRegistry()
        self.view = Conversation(welcome or self._greeting, id="conversation")
        self._times = times
        self._views: dict[int, ItemView] = {}
        self._groups: dict[int, GroupLine] = {}
        self._subagents: dict[str, SubagentView] = {}

    def _greeting(self) -> Widget:
        labels = self.session.labels
        lines = [Static(content(labels.welcome), classes="greeting")]
        if labels.hint:
            lines.append(Static(content(labels.hint), classes="hint"))
        return VerticalGroup(*lines)

    async def start(self) -> None:
        """Keep the newest item in sight. The view must be mounted."""
        self.view.anchor()

    async def stop(self) -> None:
        """End the open text streams."""
        for view in self.view.query(ItemView):
            await view.end_stream()

    def render(self, card: Card) -> Widget:
        """
        Draw a card.

        Args:
            card (Card): The card.

        Returns:
            Widget: One Textual widget that holds the card.
        """
        return draw_card(
            card,
            self.session.labels,
            components=self.components,
            media=self.session.media,
        )

    async def post(self, item: Item) -> ItemView:
        """
        Add an item at the end of the chat.

        Args:
            item (Item): The new item.

        Returns:
            ItemView: The reference for later changes.
        """
        self.view.add_class("-started")
        view = self._view_of(item)
        view.has_time = self._times and not item.subagent
        self._views[id(item)] = view
        owner = self._subagents.get(item.subagent)
        await (owner.work if owner else self.view.items).mount(view)
        if isinstance(view, SubagentView):
            self._subagents[item.id] = view
        await view.show()
        if owner:
            await owner.show()
        await self._group_calls()
        return view

    def _view_of(self, item: Item) -> ItemView:
        """Choose the widget for an item."""
        if isinstance(item, SubagentItem):
            return SubagentView(item, self.session, self.components)
        if isinstance(item, MessageItem) and item.role != "user":
            return AnswerView(item, self.session, self.components)
        if isinstance(item, MessageItem) and not item.subagent:
            return SaidView(item, self.session, self.components)
        kind = ItemView
        if isinstance(item, ReasoningItem) or (
            isinstance(item, ToolItem)
            and self.session.cards.find("tool", item.name) is None
            and self.components.find("tool", item.name) is None
        ):
            kind = FoldView
        return kind(item, self.session, self.components)

    async def _group_calls(self) -> None:
        """Put one line above tool calls in a row."""
        groups = {id(group.items[0]): group for group in self.session.tool_groups()}
        for key in self._groups.keys() - groups.keys():
            await self._groups.pop(key).dissolve()
        for key, group in groups.items():
            views = [self._views[id(i)] for i in group.items if id(i) in self._views]
            if not views:
                continue
            if key not in self._groups:
                self._groups[key] = GroupLine()
                around = views[0].parent
                assert isinstance(around, VerticalGroup)
                await around.mount(self._groups[key], before=views[0])
            self._groups[key].hold(group, views, self.session.labels)

    async def update(self, ref: ItemView, item: Item) -> None:
        """
        Draw a changed item in its place.

        Args:
            ref (ItemView): What `post` returned.
            item (Item): The item as it is now.
        """
        await ref.show()
        if isinstance(item, ToolItem):
            await self._group_calls()

    async def stream(
        self, ref: ItemView, item: MessageItem | ReasoningItem, delta: str
    ) -> None:
        """
        Add streamed text to a message or to reasoning.

        Args:
            ref (ItemView): What `post` returned.
            item (MessageItem | ReasoningItem): The item, with the whole text so far.
            delta (str): The new text.
        """
        await ref.add_text(delta)

    async def delete(self, ref: ItemView) -> None:
        """
        Remove an item.

        Args:
            ref (ItemView): What `post` returned.
        """
        await ref.end_stream()
        self._views.pop(id(ref.item), None)
        if self._subagents.get(ref.item.id) is ref:
            del self._subagents[ref.item.id]
        await self._group_calls()
        await ref.remove()
        if owner := self._subagents.get(ref.item.subagent):
            await owner.show()
        if not self._views:
            # The greeting of a new conversation
            self.view.remove_class("-started")

    def decode_interaction(
        self, payload: Button.Pressed | CardControl.Given
    ) -> Interaction:
        """
        Turn a click on a card's button, or a choice in a card without one, into an
        interaction.

        Args:
            payload (Button.Pressed | CardControl.Given): Textual's message for the
                click, or the one of the box.

        Returns:
            Interaction: The item, the button or the list with its value, and the values
                of the card's lists and boxes.
        """
        widget: CardButton | CardControl
        value: Any
        if isinstance(payload, CardControl.Given):
            widget = payload.box
            widget_id, value = widget.box.id, widget.answer()
        else:
            assert isinstance(payload.button, CardButton)
            widget = payload.button
            widget_id, value = widget.widget_id, widget.widget_value
        view = widget.query_ancestor(ItemView)
        return Interaction(
            item_id=view.item.id,
            widget_id=widget_id,
            value=value,
            values=card_values(view),
        )

    async def set_status(self, status: Status, suggestions: Sequence[str]) -> None:
        """
        Tell the app what the chat does now.

        Args:
            status (Status): idle, running or waiting.
            suggestions (Sequence[str]): The messages to offer.
        """
        is_in_card = self.session._is_in_card_call
        self.view.post_message(
            Conversation.StatusChanged(status, suggestions, is_in_card=is_in_card)
        )


def _control_id(control: Widget) -> str:
    """The id that the card gives a button, a list or a box."""
    if isinstance(control, CardButton):
        return control.widget_id
    return control.name or ""


def _look(item: Item) -> tuple[Any, ...]:
    """What an item shows besides its card, to see whether it changed."""
    if isinstance(item, ToolItem):
        return (item.status, item.text, dict(item.arguments))
    if isinstance(item, ApprovalItem):
        return (item.status,)
    if isinstance(item, NoticeItem):
        return (item.text, item.retry)
    if isinstance(item, MessageItem | ReasoningItem):
        files = item.attachments if isinstance(item, MessageItem) else ()
        return (item.text, item.done, files)
    return ()


def _tool_line(item: ToolItem, labels: Labels) -> Content:
    """A tool call as one line: a sign, the name in words and, until it is done, the status."""
    word = "" if item.status == "done" else labels.tool_status[item.status]
    return _status_line(item.status, labels.tool(item.name), word)


def _status_line(status: str, text: str, word: str) -> Content:
    sign, color = _TOOL_SIGNS[status]
    end = f" · {plain(word)}" if word else ""
    return Content.assemble((sign, color), f" {plain(text)}{end}")


def _shortened(text: str) -> str:
    """The start of a long text."""
    return text if len(text) <= _LONGEST_DETAIL else f"{text[:_LONGEST_DETAIL]} …"


def _release(view: ItemView) -> None:
    """Show a tool call on its own again."""
    view.display = True
    view.remove_class("-grouped", "-last")
