import fcntl
import json
import os

from .ledger import GENESIS, _h


class LedgerCorrupt(Exception):
    pass


class LedgerLocked(Exception):
    pass


class LedgerBroken(Exception):
    pass


def _read_all(fd):
    out, off = [], 0
    while True:
        chunk = os.pread(fd, 1 << 20, off)
        if not chunk:
            return b"".join(out)
        out.append(chunk)
        off += len(chunk)


class FileLedger:
    """Ledger berantai hash di file. Setiap append di-fsync sebelum dianggap ada.
    Ekor yang robek (crash saat menulis) dibuang; kerusakan di tengah = fatal.
    Gagal tulis/fsync = ledger diracuni (tidak ada append lagi)."""

    def __init__(self, path):
        self.path = path
        self._entries = []
        self._broken = False
        self.torn_tail_dropped = False
        existed = os.path.exists(path)
        self._fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
        os.fchmod(self._fd, 0o600)
        try:
            fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(self._fd)
            raise LedgerLocked(path)
        try:
            if not existed:
                self._fsync_dir()
            self._load()
        except Exception:
            os.close(self._fd)
            self._fd = None
            raise

    def _fsync_dir(self):
        d = os.open(os.path.dirname(os.path.abspath(self.path)), os.O_RDONLY)
        try:
            os.fsync(d)
        finally:
            os.close(d)

    def _load(self):
        data = _read_all(self._fd)
        *lines, tail = data.split(b"\n")
        prev = GENESIS
        for raw in lines:
            try:
                e = json.loads(raw.decode("utf-8"))
                body = {"run": e["run"], "event": e["event"], "prev": e["prev"]}
                ok = (set(e) == {"run", "event", "prev", "hash"}
                      and isinstance(e["run"], str) and isinstance(e["event"], str)
                      and e["prev"] == prev and _h(body) == e["hash"])
            except (UnicodeDecodeError, ValueError, KeyError, TypeError):
                ok = False
            if not ok:
                raise LedgerCorrupt(f"entri ke-{len(self._entries)} rusak")
            self._entries.append(e)
            prev = e["hash"]
        if tail:   # ekor tanpa newline = tulisan yang terputus oleh crash
            os.ftruncate(self._fd, len(data) - len(tail))
            os.fsync(self._fd)
            self.torn_tail_dropped = True

    def append(self, run, event):
        if self._fd is None or self._broken:
            raise LedgerBroken("ledger ditutup atau rusak")
        prev = self._entries[-1]["hash"] if self._entries else GENESIS
        body = {"run": run, "event": event, "prev": prev}
        entry = {**body, "hash": _h(body)}
        line = (json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n").encode()
        try:
            size = os.fstat(self._fd).st_size
            n = os.write(self._fd, line)
            if n != len(line):
                os.ftruncate(self._fd, size)
                raise OSError("short write")
            os.fsync(self._fd)
        except BaseException:
            self._broken = True   # jangan coba lagi setelah gagal fsync
            raise
        self._entries.append(entry)

    def events(self, run):
        return [e["event"] for e in self._entries if e["run"] == run]

    def entries(self):
        return [(e["run"], e["event"]) for e in self._entries]

    def verify(self):
        prev = GENESIS
        for e in self._entries:
            body = {"run": e["run"], "event": e["event"], "prev": e["prev"]}
            if e["prev"] != prev or _h(body) != e["hash"]:
                return False
            prev = e["hash"]
        return True

    def close(self):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
