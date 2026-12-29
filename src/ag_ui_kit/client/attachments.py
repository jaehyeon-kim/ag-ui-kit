"""The files of a message: which ones a chat takes, and how they travel in AG-UI."""

from __future__ import annotations

import base64
import mimetypes
import stat
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from ag_ui.core import (
    AudioInputPart,
    DocumentInputPart,
    ImageInputPart,
    InputContentDataSource,
    MultimodalInputCapabilities,
    VideoInputPart,
)

from ag_ui_kit.client.errors import AttachmentError
from ag_ui_kit.client.items import Attachment
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.config import MAX_ATTACHMENT_SIZE, MAX_ATTACHMENTS

ATTACHMENT_TYPES = (
    "image/png",
    "image/jpeg",
    "image/gif",
    "image/webp",
    "application/pdf",
    "text/*",
)
"""The files that most models read."""

_PARTS: dict[str, Any] = {
    "image": ImageInputPart,
    "audio": AudioInputPart,
    "video": VideoInputPart,
}
_INPUTS = ("image", "audio", "video", "pdf", "file")
_UNKNOWN_TYPES = ("", "application/octet-stream")


@dataclass(frozen=True, kw_only=True)
class Attachments:
    """Lets the user send files, and says which ones.

    Example:
        ```python
        photos = Attachments(types=["image/*"], max_count=3)
        web.run("http://127.0.0.1:8000/", attachments=photos)
        ```
    """

    types: Sequence[str] = ATTACHMENT_TYPES
    """The types of the files, such as `image/png`, or `image/*` for every image."""
    max_size: int = MAX_ATTACHMENT_SIZE
    """The largest file, in bytes. Every later run of the conversation sends it again."""
    max_count: int = MAX_ATTACHMENTS
    """The files that one message may have."""

    def __post_init__(self) -> None:
        """Check the limits.

        Raises:
            ValueError: No type is given, one is not a type, or a limit is below 1.
        """
        if isinstance(self.types, str) or not self.types:
            raise ValueError('`types` takes a list of types, such as ["image/*"]')
        for entry in self.types:
            if entry.count("/") != 1:
                raise ValueError(
                    f"{entry!r} is not a type of file. Write it as image/png or image/*"
                )
        if self.max_size < 1 or self.max_count < 1:
            raise ValueError("`max_size` and `max_count` take a number above 0")

    def refusal(
        self,
        name: str,
        media_type: str,
        size: int,
        *,
        count: int = 1,
        inputs: MultimodalInputCapabilities | None = None,
        labels: Labels | None = None,
    ) -> str:
        """Say why a file cannot be sent.

        Args:
            name: The name of the file.
            media_type: Its type, as `type_of` returns it.
            size: Its size in bytes.
            count: How many files the message has with this one.
            inputs: What the agent takes, when it says so.
            labels: The texts of the interface.

        Returns:
            A sentence for the user, or an empty text for a file that can be sent.
        """
        labels = labels or Labels()
        if not self.are_taken(inputs):
            return labels.files_unsupported
        if not any(fnmatchcase(media_type, entry.lower()) for entry in self.types):
            return fill(labels.file_type, name=name)
        if not _takes(inputs, media_type):
            return fill(labels.file_unsupported, name=name)
        if size == 0:
            return fill(labels.file_empty, name=name)
        if size > self.max_size:
            return fill(labels.file_size, name=name, limit=size_text(self.max_size))
        if count > self.max_count:
            return fill(labels.file_count, count=str(self.max_count))
        return ""

    def are_taken(self, inputs: MultimodalInputCapabilities | None) -> bool:
        """Tell whether the agent takes any of these files.

        Args:
            inputs: What the agent takes, when it says so.

        Returns:
            False only for an agent that says no to each of the types.
        """
        return any(
            _takes(inputs, media_type)
            for entry in self.types
            for media_type in (_examples(entry))
        )


def _examples(entry: str) -> Iterable[str]:
    """List a type for each input of AG-UI that an entry of `types` allows."""
    samples = ("image/png", "audio/mpeg", "video/mp4", "application/pdf", "text/plain")
    found = [sample for sample in samples if fnmatchcase(sample, entry.lower())]
    return found or [entry.lower()]


def _takes(inputs: MultimodalInputCapabilities | None, media_type: str) -> bool:
    """Tell whether an agent takes a type. One that does not say may take it."""
    if inputs is None:
        return True
    family = media_type.partition("/")[0]
    if media_type == "application/pdf":
        family = "pdf"
    elif family not in _PARTS:
        family = "file"
    return getattr(inputs, family) is not False


def type_of(name: str, claimed: str | None = None) -> str:
    """Return the type of a file, without looking into it.

    Args:
        name: The name of the file.
        claimed: What the browser says. It says nothing about a rare ending.

    Returns:
        The type, such as `image/png`.
    """
    media_type = (claimed or "").partition(";")[0].strip().lower()
    if media_type in _UNKNOWN_TYPES:
        media_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
    return media_type


def looks_like(media_type: str, data: bytes) -> bool:
    """Tell whether the content of a file can be of its type.

    Args:
        media_type: The type.
        data: The content.

    Returns:
        False when an image or a PDF does not start as one, or a text holds a zero byte.
        True for a type that is not known here.
    """
    match media_type:
        case "image/png":
            return data.startswith(b"\x89PNG\r\n\x1a\n")
        case "image/jpeg":
            return data.startswith(b"\xff\xd8\xff")
        case "image/gif":
            return data.startswith((b"GIF87a", b"GIF89a"))
        case "image/webp":
            return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        case "application/pdf":
            # Readers accept a few bytes before the header
            return b"%PDF-" in data[:1024]
    return not (media_type.startswith("text/") and b"\0" in data)


def read_file(path: Path, limits: Attachments, labels: Labels) -> Attachment:
    """Read a file from the disk of this computer.

    Args:
        path: The file.
        limits: The limits of the chat. A file above them is not read.
        labels: The texts of the interface.

    Returns:
        The file.

    Raises:
        AttachmentError: The file is not there, cannot be read or is too large.
    """
    unreadable = fill(labels.file_unreadable, name=path.name or str(path))
    try:
        # A pipe or a device would never end
        if not stat.S_ISREG(path.stat().st_mode):
            raise AttachmentError(unreadable)
        with path.open("rb") as file:
            data = file.read(limits.max_size + 1)
    except (OSError, ValueError) as error:
        raise AttachmentError(unreadable) from error
    if len(data) > limits.max_size:
        limit = size_text(limits.max_size)
        raise AttachmentError(fill(labels.file_size, name=path.name, limit=limit))
    return Attachment(name=path.name, media_type=type_of(path.name), data=data)


def to_part(attachment: Attachment) -> Any:
    """Turn a file into a part of a message of AG-UI.

    Args:
        attachment: The file.

    Returns:
        An image, audio, video or document part that holds the file.
    """
    family = attachment.media_type.partition("/")[0]
    return _PARTS.get(family, DocumentInputPart)(
        source=InputContentDataSource(
            value=base64.b64encode(attachment.data).decode(),
            mime_type=attachment.media_type,
        ),
        metadata={"filename": attachment.name},
    )


def files_in(content: Any) -> tuple[Attachment, ...]:
    """Read the files of a message, which an agent may have sent back.

    Args:
        content: The content of the message.

    Returns:
        The files. One that the message only names, such as by an address, has no data.
    """
    if not isinstance(content, list):
        return ()
    return tuple(_to_attachment(part) for part in content if part.type != "text")


def _to_attachment(part: Any) -> Attachment:
    """Read one part. The agent can have written anything into it."""
    metadata = part.metadata if isinstance(part.metadata, dict) else {}
    source, data = part.source, b""
    if source.type == "data":
        try:
            data = base64.b64decode(source.value, validate=True)
        except ValueError:
            data = b""
    media_type = getattr(source, "mime_type", None) or "application/octet-stream"
    if not looks_like(media_type, data):
        data = b""
    name = metadata.get("filename")
    return Attachment(
        name=name if isinstance(name, str) else "", media_type=media_type, data=data
    )


def size_text(size: int) -> str:
    """Write a size for the user.

    Args:
        size: The size in bytes.

    Returns:
        The size, such as "340 KB" or "1.4 MB".
    """
    if size < 1024:
        return f"{size} B"
    number, unit = size / 1024, "KB"
    # What would round to 1024 KB is 1 MB
    if number >= 1023.5:
        number, unit = number / 1024, "MB"
    text = f"{number:.0f}" if number >= 10 or unit == "KB" else f"{number:.1f}"
    return f"{text.removesuffix('.0')} {unit}"
