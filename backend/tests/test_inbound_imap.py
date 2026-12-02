"""Le client IMAP contre un faux serveur (aucune connexion réseau)."""

from typing import Any

from recup.inbound.imap import ImapMailbox


class _FakeImap:
    def __init__(self, messages: dict[bytes, bytes]) -> None:
        self.messages = messages
        self.calls: list[tuple[Any, ...]] = []

    def login(self, user: str, password: str) -> tuple[str, list[bytes]]:
        self.calls.append(("login", user))
        return "OK", [b""]

    def select(self, mailbox: str) -> tuple[str, list[bytes]]:
        self.calls.append(("select", mailbox))
        return "OK", [str(len(self.messages)).encode()]

    def uid(self, command: str, *args: Any) -> tuple[str, list[Any]]:
        self.calls.append(("uid", command, *args))
        if command == "SEARCH":
            return "OK", [b" ".join(self.messages)]
        if command == "FETCH":
            uid = args[0]
            return "OK", [(b"1 (UID " + uid + b" BODY[] {10}", self.messages[uid]), b")"]
        return "OK", [b""]

    def expunge(self) -> tuple[str, list[bytes]]:
        self.calls.append(("expunge",))
        return "OK", [b""]

    def logout(self) -> tuple[str, list[bytes]]:
        self.calls.append(("logout",))
        return "BYE", [b""]


def _mailbox(fake: _FakeImap) -> ImapMailbox:
    return ImapMailbox("imap.example", 993, "boite@example.com", "secret", factory=lambda host, port: fake)  # type: ignore[arg-type,return-value]


def test_fetch_reads_without_marking_as_read() -> None:
    fake = _FakeImap({b"7": b"email 7", b"9": b"email 9"})
    messages = _mailbox(fake).fetch()
    assert [(m.uid, m.raw) for m in messages] == [(b"7", b"email 7"), (b"9", b"email 9")]
    assert ("uid", "FETCH", b"7", "(BODY.PEEK[])") in fake.calls
    assert fake.calls[-1] == ("logout",)


def test_fetch_empty_mailbox() -> None:
    assert _mailbox(_FakeImap({})).fetch() == []


def test_delete_flags_and_expunges() -> None:
    fake = _FakeImap({})
    _mailbox(fake).delete([b"7", b"9"])
    assert ("uid", "STORE", "7,9", "+FLAGS", "(\\Deleted)") in fake.calls
    assert ("expunge",) in fake.calls


def test_delete_nothing_does_not_connect() -> None:
    fake = _FakeImap({})
    _mailbox(fake).delete([])
    assert fake.calls == []
