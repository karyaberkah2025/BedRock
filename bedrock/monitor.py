from .ledger import Ledger

LIVE = ("ADMITTED", "RUNNING")


class Denied(Exception):
    pass


class Down(Exception):
    pass


class BadState(Exception):
    pass


class Monitor:
    def __init__(self, driver, ledger=None):
        self.driver = driver
        self.ledger = ledger or Ledger()
        self.state = {}   # run -> NEW | ADMITTED | RUNNING | DESTROYED
        self.cert = {}    # run -> (verdict, epoch)
        self.up = True
        self.epoch = 0

    def _check(self, run, expected):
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
        # MUTATION TEST: create VM before writing ADMIT to the ledger.
        try:
            self.driver.create(run)
        except Exception:
            self._destroy(run)
            raise
        self.ledger.append(run, "ADMIT")
        self.state[run] = "ADMITTED"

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
