"""The texts of the interface, in one object, so that a chat can speak another language."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, fields

from ag_ui_kit.client.inspector import InspectedLine
from ag_ui_kit.client.items import ReasoningItem, SubagentItem, ToolGroup
from ag_ui_kit.client.usage import Usage
from ag_ui_kit.models import Problem

TOOL_STATUS = {
    "running": "running",
    "waiting": "waiting for you",
    "done": "done",
    "denied": "denied",
    "failed": "failed",
}
"""What the user reads for each status of a tool call."""


@dataclass(frozen=True, kw_only=True)
class Labels:
    """Every text that a chat shows, in English by default.

    A name in braces, such as `{key}`, is filled in by the chat. The messages of errors are
    not here, because they help the one who runs the agent.

    Example:
        ```python
        labels = Labels(
            welcome="Womit kann ich helfen?",
            placeholder="Nachricht schreiben",
            language="de",
            tools={"list_orders": "Bestellungen"},
        )
        web.run("http://127.0.0.1:8000/", labels=labels)
        ```
    """

    language: str = "en"
    """The language of the texts, such as `de` or `pt-BR`. A screen reader on the web takes
    the pronunciation from it."""

    # An empty chat
    welcome: str = "How can I help?"
    """The greeting of an empty chat. The suggestions stand below it."""
    hint: str = ""
    """A line below the greeting."""

    # The message box
    placeholder: str = "Write a message"
    message: str = "Message"
    """The name of the message box, for a screen reader."""
    send: str = "Send"
    stop: str = "Stop"
    commands: str = "Commands"
    """The name of the list that a slash opens, for a screen reader."""
    command_failed: str = "/{name} failed"

    # The files of a message
    attach: str = "Add files"
    attachments: str = "Files"
    """The name of the list of files, for a screen reader."""
    remove_file: str = "Remove {name}"
    file_type: str = "{name} is not a type of file that this chat takes."
    file_size: str = "{name} is larger than {limit}, the limit."
    file_count: str = "A message takes up to {count} files."
    file_empty: str = "{name} is empty."
    file_damaged: str = "{name} is damaged, or its name has the wrong ending."
    file_unreadable: str = "{name} cannot be read."
    file_unsupported: str = "The agent does not take files such as {name}."
    files_unsupported: str = "The agent takes no files."

    # Speech, on the web
    record: str = "Speak a message"
    stop_recording: str = "Finish speaking"
    microphone_asked: str = "Waiting for the microphone. Your browser may ask for it."
    listening: str = (
        "Listening. Press the button again to finish, or Escape to discard."
    )
    transcribing: str = "Turning your words into text"
    speech_empty: str = "No words were heard."
    speech_failed: str = (
        "Your words could not be turned into text. Try again, or write."
    )
    microphone_refused: str = "The browser does not let this page use the microphone."
    microphone_missing: str = "No microphone was found."
    microphone_insecure: str = "The microphone needs a page over https."
    read_aloud: str = "Read aloud"
    stop_reading: str = "Stop reading"
    no_voice: str = "This device has no voice for the language of the answer."

    # What the chat does now
    working: str = "The agent is working."
    press_to_stop: str = "Press {key} to stop it."
    waiting: str = "Answer the question above, or press {key} to cancel it."
    busy_running: str = "The agent is still answering. Wait or stop it first."
    busy_waiting: str = "The agent waits for an answer. Give it first."
    stopped: str = "Stopped"
    stopped_alone: str = "Stopped, because nobody had this conversation open"
    """Stands in place of `stopped` when the time limit for such a run has ended it."""
    agent_stopped: str = "The agent stopped the run"
    run_ended: str = "The run ended before the result."
    try_again: str = "Try again"

    # A message
    copy: str = "Copy"
    copied: str = "Copied"
    copy_code: str = "Copy the code"
    regenerate: str = "Answer again"
    edit: str = "Edit"
    edit_note: str = "The messages below this one are removed."
    """Stands beside a message that the user changes."""
    waiting_messages: str = "Sent when the agent is done"
    """The title of the messages that the user sent during a run."""
    remove: str = "Remove"
    good_answer: str = "Good answer"
    bad_answer: str = "Bad answer"
    rating_comment: str = "What was wrong? (optional)"
    """The box below an answer that the user has just rated as a bad one."""
    newest_message: str = "Go to the newest message"
    answers: str = "Answers"
    """Goes from the message box of the terminal to the newest answer."""
    back: str = "Back"
    """Goes from an answer back to the message box."""

    # The tokens of an answer
    tokens: str = "Tokens: {count}"
    tokens_split: str = "{input} in, {output} out"
    """Follows `tokens` when the agent reports both."""
    tokens_unknown: str = "unknown"
    """Stands in place of a count that the agent does not report."""
    tokens_at_least: str = "at least {count}"
    """Stands in place of the count when the agent did not report every run."""

    # What the agent thinks
    thinking: str = "Thinking"
    thought: str = "Thought for {seconds} seconds"
    thought_briefly: str = "Thought for a moment"
    """Stands in place of `thought` below two seconds."""

    # A tool call
    tools: Mapping[str, str] = field(default_factory=dict)
    """The words for a tool or a sub-agent, by its name. Without them, `list_orders` is
    "List orders"."""
    tool_running: str = "running"
    tool_waiting: str = "waiting for you"
    tool_done: str = "done"
    tool_denied: str = "denied"
    tool_failed: str = "failed"
    tools_used: str = "Used {count} tools"
    """Two or more calls in a row, which open."""
    tools_failed: str = "{count} failed"
    """Follows `tools_used` when a call of the group failed."""
    tool_function: str = "Function"
    tool_arguments: str = "Arguments"
    tool_result: str = "Result"
    no_rows: str = "No rows"
    """Stands in an empty table."""

    # The inspector
    inspector: str = "Inspector"
    """The name of the panel, and of the button that opens it."""
    close_inspector: str = "Close the inspector"
    inspector_events: str = "Events"
    inspector_tools: str = "Tools"
    inspector_state: str = "State"
    inspector_runs: str = "Inspector run"
    """The name of the list of runs, for a screen reader."""
    inspector_run: str = "Run {number}"
    """The name of one run in it."""
    inspector_save: str = "Save the events"
    inspector_saved: str = "Saved as {file}"
    """Where the terminal has written the events."""
    inspector_not_saved: str = "The events were not saved: {reason}"
    inspector_failed: str = "The run failed: {error}"
    inspector_stopped: str = "The run was stopped."
    inspector_left_out: str = (
        "{count} more events are not kept, because the run is long."
    )
    inspector_not_shown: str = "{count} more lines are only in the saved file."
    inspector_no_events: str = "No events yet. Send a message."
    inspector_no_tools: str = "The agent has named and called no tool."
    inspector_no_state: str = "The agent and the interface share no state."
    inspector_frontend: str = "runs in the interface"
    inspector_calls: str = "calls: {count}"
    inspector_model: str = "Another model"
    """Stands in place of the name of a model that the agent did not give."""
    inspector_cached: str = "{count} from the cache"
    inspector_cache_write: str = "{count} written to the cache"
    inspector_reasoning: str = "{count} to think"
    inspector_conversation: str = "In this conversation: {count}"
    """The tokens of all runs of the conversation."""

    # A sub-agent
    subagent: str = "Sub-agent"
    """Stands in place of a name that the agent did not give."""
    subagent_running: str = "{name}: working"
    subagent_waiting: str = "{name}: waiting for you"
    subagent_done: str = "{name}: done"
    subagent_failed: str = "{name}: failed"

    # The agents that the user chooses from
    agent: str = "Agent"
    """The name of the choice, for a screen reader."""

    # The settings of the agent
    settings: str = "Settings"
    """The name of the button beside the message box, and of the card that it opens."""

    # A question of the agent
    question: str = "{tool}?"
    """The title of the question whether a tool may run."""
    agent_asks: str = "The agent asks"
    """The title of a question that is not about a tool."""
    approve: str = "Approve"
    deny: str = "Deny"
    submit: str = "Send"
    cancel: str = "Cancel"
    approved: str = "Approved"
    denied: str = "Denied"
    answered: str = "Sent"
    cancelled: str = "Cancelled"
    expired: str = "Expired"
    yes: str = "Yes"
    no: str = "No"
    choose: str = "Choose"
    """Stands in a list without a choice."""
    value_missing: str = "{field} is missing"
    value_no_number: str = "{field} takes a number, not {value}"
    value_no_json: str = "{field} takes JSON such as {example}, not {value}"
    value_invalid: str = "{field} is not valid"
    value_low: str = "{field} must be {limit} or more"
    value_high: str = "{field} must be {limit} or less"
    value_early: str = "{field} must be {limit} or later"
    value_late: str = "{field} must be {limit} or earlier"
    value_step: str = "{field} goes up in steps of {limit}"
    value_order: str = "{field} ends before it starts"

    # The widgets of a card
    required: str = "required"
    """Stands beside the label of a box that has to be filled in."""
    range_start: str = "From"
    range_end: str = "To"
    limits: str = "{min} to {max}"
    """Stands in the empty number box that the terminal draws for a slider."""
    search: str = "Search"
    no_match: str = "Nothing found"
    stars: str = "{count} of {max}"
    """The name of each star of a rating, for a screen reader."""
    task_waiting: str = "waiting"
    task_running: str = "running"
    task_done: str = "done"
    task_failed: str = "failed"
    task_skipped: str = "skipped"
    tasks_done: str = "{done} of {count} done"
    alert_info: str = "Note"
    """The four names of the sign of an alert, for a screen reader."""
    alert_success: str = "Success"
    alert_warning: str = "Warning"
    alert_danger: str = "Error"
    rise: str = "up"
    """Reads the sign of a change aloud, as `fall` does."""
    fall: str = "down"
    trend: str = "Trend: {values}"
    chart: str = "Chart"
    """The name of a chart without a title and a text, for a screen reader."""
    more_values: str = "{count} more"
    """Ends a list of numbers that is too long to show or to read aloud."""
    diagram: str = "Diagram"
    map: str = "Map"
    video: str = "Video"
    audio: str = "Sound"
    larger: str = "Show {name} larger"
    smaller: str = "Close the large picture"
    earlier: str = "Show the ones before"
    further: str = "Show the next ones"
    new_tab: str = "opens in a new tab"
    rows_shown: str = "{first} to {last} of {count}"
    """Stands below a table with pages."""
    earlier_rows: str = "Earlier rows"
    later_rows: str = "Later rows"
    not_shown: str = "This chat cannot show {type}."
    """Stands in place of a widget that is not known and brings no text."""

    # An interface that the agent draws
    interface_building: str = "Drawing"
    """Stands in the place of an interface until it is there."""
    interface_failed: str = "The agent could not draw its interface."
    interface_refused: str = "This interface of the agent is not shown: {reason}."
    function_waiting: str = "Waiting for an answer"
    """Stands below a button whose function is not done, and below a value that the agent
    has yet to work out."""
    function_failed: str = "{name} failed."
    """Stands below a button whose function raised an error."""
    function_unanswered: str = "The agent did not answer."
    question_function: str = "This button does not answer the question of the agent."
    """Tells the user of a button that calls a function, while the agent waits."""
    functions_stopped: str = (
        "Stopped after {count} runs that the card or the agent started without you."
    )

    # A page of the agent
    page: str = "Page"
    """The title of a page that has none."""
    page_note: str = "Made by the agent"
    """Stands beside the title, so that nobody takes the page for a part of the chat."""
    page_loading: str = "Loading the page"
    page_failed: str = "This page cannot be shown: {reason}."
    page_closed: str = "The page was closed, because it tried to leave its frame or sent too many messages."
    page_open_link: str = "The page wants to open this address:"
    page_send: str = "The page wants to send this message for you:"
    page_download: str = "The page wants to save this on your device:"
    page_more: str = "There is more. Scroll to read all of it."
    page_context: str = "The agent gets this from the page with your messages:"
    page_context_stop: str = "Do not send it"
    page_larger: str = "Full screen"
    page_smaller: str = "Leave full screen"
    open_link: str = "Open"
    page_not_shown: str = "A page that only the web chat shows."

    # The conversations that the chat keeps
    conversations: str = "Conversations"
    """The title of the list, and the name of the button that shows it."""
    new_conversation: str = "New conversation"
    close_conversations: str = "Close the list"
    no_conversations: str = "No conversations yet"
    more_conversations: str = "Show more"
    conversation_running: str = "The agent is working"
    """Stands in the list at a conversation whose agent works."""
    conversation_waiting: str = "Waits for your answer"
    """Stands in the list at a conversation whose agent asked something."""
    search_conversations: str = "Search the conversations"
    no_conversation_found: str = "No conversation has these words"
    more_actions: str = "More"
    pin: str = "Pin"
    unpin: str = "Unpin"
    pinned: str = "Pinned"
    """Stands at a conversation that the user keeps at the top of the list."""
    export_markdown: str = "Save as Markdown"
    export_json: str = "Save as JSON"
    exported: str = "Saved as {file}"
    not_exported: str = "The conversation was not saved: {reason}"
    user: str = "User"
    """Stands above the messages of the user in a saved conversation."""
    branch: str = "Continue in a new conversation"
    continued: str = "{title} (continued)"
    """The title of a conversation that goes on from a message of another one."""
    rename: str = "Rename"
    delete: str = "Delete"
    delete_question: str = "Delete “{title}”?"
    delete_many: str = "Delete conversations"
    delete_many_question: str = (
        "Delete all conversations, or those without a change for {days} days? Pinned ones "
        "go only with all."
    )
    delete_old: str = "Older ones"
    delete_all: str = "All"
    save: str = "Save"
    not_saved: str = "This conversation is not saved: {reason}"
    busy_elsewhere: str = "This conversation goes on in another window. Open it again once the agent is done."
    kept_as_copy: str = (
        "This conversation was changed in another window. Yours goes on as a copy."
    )

    # What the chat says while the user looks at another window
    answer_ready: str = "The answer is ready"
    allow_notices: str = "Tell me when an answer is ready"
    """The button that asks the browser for its permission."""

    # The web page
    open_chat: str = "Open the chat"
    close_chat: str = "Close the chat"

    # The keys of the terminal
    earlier_messages: str = "Earlier messages"
    """The key, and the title of the list that it opens."""
    open_editor: str = "Open in the editor"
    no_editor: str = "Name your editor in the variable VISUAL or EDITOR first."
    editor_failed: str = "The editor did not open: {reason}"
    quit: str = "Quit"
    press_to_quit: str = "Press {key} to quit."
    """Answers Ctrl+C, which does not quit."""
    switch_theme: str = "Light or dark"
    """The name of the button on the web too."""
    image: str = "Image"
    """Stands before the description of a picture, which a terminal cannot show."""

    def __post_init__(self) -> None:
        """Check the texts, so that a wrong one is found before the chat needs it.

        Raises:
            TypeError: A text is not a string.
            ValueError: A text holds a name in braces that the chat does not fill in.
        """
        for entry in fields(self):
            value = getattr(self, entry.name)
            if entry.name == "tools":
                continue
            if not isinstance(value, str):
                raise TypeError(f"{entry.name} is {value!r}, and it takes a text")
            known = _names_in(str(entry.default))
            if unknown := _names_in(value) - known:
                allowed = ", ".join(f"{{{name}}}" for name in sorted(known)) or "none"
                raise ValueError(
                    f"{entry.name} holds {{{min(unknown)}}}, which the chat does not "
                    f"fill in. It fills in: {allowed}"
                )

    def tool(self, name: str) -> str:
        """Return the words for a tool.

        Args:
            name: The name of the tool.

        Returns:
            The words from `tools`, or the name as words.
        """
        return self.tools.get(name) or tool_label(name)

    def reasoning(self, item: ReasoningItem) -> str:
        """Return the line for what the agent thinks.

        Args:
            item: The reasoning.

        Returns:
            "Thinking" while it goes on, and then how long it took.
        """
        if not item.done:
            return self.thinking
        seconds = round(item.seconds)
        if seconds < 2:
            return self.thought_briefly
        return fill(self.thought, seconds=str(seconds))

    def problem(self, name: str, problem: Problem) -> str:
        """Return why the answer of a box is not sent.

        Args:
            name: The label of the box.
            problem: What is wrong.

        Returns:
            The line that stands below the box.
        """
        text: str = getattr(self, f"value_{problem.kind}")
        # The label comes last, because an agent may write braces into it
        return fill(fill(text, limit=problem.limit), field=name)

    def tool_group(self, group: ToolGroup) -> str:
        """Return the line for several calls in a row.

        Args:
            group: The calls.

        Returns:
            The words for the tool that runs now, or how many tools were used.
        """
        if group.running is not None:
            return self.tool(group.running.name)
        text = fill(self.tools_used, count=str(len(group.items)))
        if group.failed:
            text += f" · {fill(self.tools_failed, count=str(group.failed))}"
        return text

    def subagent_line(self, item: SubagentItem) -> str:
        """Return the line for a sub-agent.

        Args:
            item: The sub-agent.

        Returns:
            Its name and what it does now, such as "Research: working".
        """
        name = item.name or self.subagent
        # A name of several words is for people already
        if item.name in self.tools or (item.name and " " not in item.name):
            name = self.tool(item.name)
        return fill(getattr(self, f"subagent_{item.status}"), name=name)

    def usage(self, usage: Usage, parts: Sequence[str] = ()) -> str:
        """Return how many tokens something took.

        Args:
            usage: The tokens.
            parts: Words that stand behind the input and the output.

        Returns:
            The count, such as "1 204 (1 100 in, 104 out)", or that it is unknown.
        """
        if usage.total_tokens is None:
            return self.tokens_unknown
        text = _number(usage.total_tokens)
        if not usage.is_complete:
            text = fill(self.tokens_at_least, count=text)
        read, written = usage.input_tokens, usage.output_tokens
        details = list(parts)
        if read is not None and written is not None:
            split = fill(
                self.tokens_split, input=_number(read), output=_number(written)
            )
            details.insert(0, split)
        return f"{text} ({', '.join(details)})" if details else text

    def inspected(self, line: InspectedLine) -> str:
        """Write what a line of the inspector is about.

        Args:
            line: The line.

        Returns:
            The text. The result of a tool that failed says so.
        """
        if line.is_error and line.type == "TOOL_CALL_RESULT":
            return f"{self.tool_failed}: {line.about}"
        return line.about

    def usage_of_models(self, usage: Usage) -> list[str]:
        """Return a line for the tokens of each model, with the parts of the counts.

        Args:
            usage: The tokens.

        Returns:
            The lines, or a single one that says that the count is unknown.
        """
        if not usage.entries:
            return [fill(self.tokens, count=self.tokens_unknown)]
        lines = []
        for entry in usage.entries:
            name = " ".join(part for part in (entry.provider, entry.model) if part)
            parts = [
                fill(text, count=_number(count))
                for text, count in (
                    (self.inspector_cached, entry.cached_input_tokens),
                    (self.inspector_cache_write, entry.cache_write_input_tokens),
                    (self.inspector_reasoning, entry.reasoning_tokens),
                )
                if count
            ]
            one = Usage(entries=(entry,), is_complete=usage.is_complete)
            count = fill(self.tokens, count=self.usage(one, parts))
            lines.append(f"{name or self.inspector_model} · {count}")
        return lines

    @property
    def tool_status(self) -> dict[str, str]:
        """The word for each status of a tool call."""
        return {status: getattr(self, f"tool_{status}") for status in TOOL_STATUS}


def _number(count: int) -> str:
    """Write a count with a space between thousands, which reads alike in all languages."""
    return f"{count:,}".replace(",", "\N{NO-BREAK SPACE}")


def fill(text: str, **values: str) -> str:
    """Put values into a text of `Labels`.

    Args:
        text: The text, with names in braces.
        values: The value for each name. A text may leave a name out.

    Returns:
        The text to show.
    """
    # Not `str.format`, which would stumble over any other brace in a text
    for name, value in values.items():
        text = text.replace(f"{{{name}}}", value)
    return text


def _names_in(text: str) -> set[str]:
    """List the names that a text holds in braces."""
    return set(re.findall(r"\{(\w+)\}", text))


def tool_label(name: str) -> str:
    """Turn the name of a tool into words for the user.

    Args:
        name: The name, such as `list_orders`, `list-orders` or `listOrders`.

    Returns:
        The words, such as "List orders". A name without a letter or a digit stays as it is.
    """
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    words = [
        word if word.isupper() and len(word) > 1 else word.lower()
        for word in re.split(r"[\s_\-./:]+", spaced)
        if word
    ]
    text = " ".join(words)
    if not any(character.isalnum() for character in text):
        return name
    return text[0].upper() + text[1:]
