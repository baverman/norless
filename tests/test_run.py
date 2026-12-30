from pathlib import Path

import pytest

from norless.maildir import Maildir
from norless.run import store_message


@pytest.mark.parametrize(
    'flags, seen, expected',
    [
        (('\\Flagged', '\\Answered'), False, 'FR'),
        (('\\Seen', '\\Deleted', '\\Draft'), False, 'DST'),
        (('\\flagged', '\\FLAGGED', '\\sEeN'), False, 'FS'),
        (('\\Draft', '\\Answered'), True, 'DRS'),
        (('\\Recent', 'custom'), False, ''),
    ],
)
def test_store_message_flags(
    tmp_path: Path, flags: tuple[str, ...], seen: bool, expected: str
) -> None:
    maildir = Maildir(str(tmp_path))
    message = b'Message-ID: <test@example.org>\r\n\r\nbody\r\n'
    store_message(maildir, 'home', 'INBOX', 1, message, flags, seen=seen)

    (stored,) = maildir.state.getall()
    assert Maildir(str(tmp_path)).get_flags(stored.fname) == expected
    folder = 'cur' if 'S' in expected else 'new'
    suffix = ':2,' + expected if expected else ''
    assert (tmp_path / folder / (stored.fname + suffix)).read_bytes() == message
