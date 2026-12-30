"""The errors ag-ui-kit raises. Each message says what is wrong and what to do."""


class AgUiKitError(Exception):
    """Base of every error ag-ui-kit raises on purpose."""


class AgentError(AgUiKitError):
    """The agent cannot be reached, or it refused the run."""


class StreamError(AgUiKitError):
    """The agent's stream breaks a rule of the AG-UI protocol."""


class ChatBusyError(AgUiKitError):
    """A message or an answer came while a run was going or an approval was open."""


class NotSentError(AgUiKitError):
    """The chat took nothing of what the user entered, so it stays in the message box."""


class AttachmentError(NotSentError):
    """A file cannot be sent. The message is a sentence for the user."""


class PageError(AgUiKitError):
    """A page of the agent cannot be shown, or it asked for what it may not have."""


class PageStateError(PageError):
    """The state of a page is not saved now, and a later try may work."""


class StoreError(AgUiKitError):
    """The file of conversations cannot be used, or it has no such conversation."""


class MissingExtraError(AgUiKitError, ImportError):
    """A module needs an extra that is not installed."""

    def __init__(self, user: str, extra: str) -> None:
        """Write the message that names the install line.

        Args:
            user: The module or command that needs the extra, such as `ag_ui_kit.web`.
            extra: Name of the extra.
        """
        super().__init__(
            f"{user} needs the {extra} extra. "
            f"Install it with pip install 'ag-ui-kit[{extra}]'"
        )
        self.extra = extra
