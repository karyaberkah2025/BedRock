from .ledger import Ledger
from .replay import replay

LIVE = ("ADMITTED", "RUNNING")


class Denied(Exception):
    pass


class Down(Exception):
    pass


class BadState(Exception):
    pass


def _valid_run(run):
    if not isinstance(run, str) or not run or run.startswith("_"):
        raise ValueError(f"nama run tidak valid: {run!r}")


class Monitor:
    def __init__(self, driver, ledger=None):
        self.driver = driver
        self.ledger = ledger or Ledger()
        self.state = {}   # run -> NEW | ADMITTED | RUNNING | DESTROYED
        self.cert = {}    # run -> (verdict, epoch)
        self.up = True
        self.epoch = 0

    @classmethod
    def boot(cls, driver, ledger):
        """Start dari ledger: state dibangun lewat replay ketat, semua VM dan run
        yang ambigu dihancurkan (I10), epoch dinaikkan secara persisten."""
        ledger.append("_monitor", "BOOT")
        states, boots = replay(ledger.entries())   # inkonsisten: gagal sebelum menulis apa pun
        m = cls(driver, ledger)
        m.state = states
        m.epoch = boots + 1
        for run in list(driver.list()):
            driver.destroy(run)
        for run, st in list(m.state.items()):
            if st in LIVE:
                ledger.append(run, "RECOVER")
                m.state[run] = "DESTROYED"
        return m

    def _check(self, run, expected):
        _valid_run(run)
        if not self.up:
            raise Down()
        cur = self.state.get(run, "NEW")
        if cur != expected:
            raise BadState(f"{run}: {cur} != {expected}")

    def issue(self, run, verdict):
        self._check(run, "NEW")
        if verdict not in ("VALID", "INVALID", "UNKNOWN"):
            raise ValueError(verdict)
        self.cert[run] = (verdict, self.epoch)

    def admit(self, run):
        self._check(run, "NEW")
        verdict, ep = self.cert.get(run, ("NONE", -1))
        if verdict != "VALID" or ep != self.epoch:   # I3: UNKNOWN = DENY
            self.ledger.append(run, "REJECT")
            self.state[run] = "DESTROYED"
            raise Denied(verdict)
        self.ledger.append(run, "ADMIT")   # niat dicatat SEBELUM efek (WAL)
        self.state[run] = "ADMITTED"
        try:
            self.driver.create(run)
        except Exception:
            self._destroy(run)
            raise

    def start(self, run):
        self._check(run, "ADMITTED")
        self.ledger.append(run, "START")
        self.state[run] = "RUNNING"
        self.driver.start(run)

    def finish(self, run):
        if not self.up:
            raise Down()
        if self.state.get(run) not in LIVE:
            raise BadState(run)
        self._destroy(run)

    def _destroy(self, run):
        self.driver.destroy(run)   # idempotent
        self.ledger.append(run, "DESTROY")
        self.state[run] = "DESTROYED"

    def crash(self):
        self.up = False

    def recover(self):
        # I10: hancurkan SEMUA VM yang dikenal driver, termasuk yatim.
        for run in list(self.driver.list()):
            self.driver.destroy(run)
        for run, st in list(self.state.items()):
            if st in LIVE:
                self.ledger.append(run, "RECOVER")
                self.state[run] = "DESTROYED"
        self.epoch += 1   # sertifikat lama tidak berlaku lagi
        self.up = True
