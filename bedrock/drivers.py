class FakeVM:
    """VM palsu untuk tes. destroy() harus idempotent."""

    def __init__(self):
        self.vms = {}

    def create(self, run):
        assert run not in self.vms, "VM sudah ada untuk run ini (melanggar I4)"
        self.vms[run] = "created"

    def start(self, run):
        self.vms[run] = "running"

    def destroy(self, run):
        self.vms.pop(run, None)

    def list(self):
        return set(self.vms)
