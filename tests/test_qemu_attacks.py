import os

import pytest

from bedrock.broker import Broker
from bedrock.drivers import QemuVM
from bedrock.monitor import Monitor
from bedrock.supervisor import run_supervised

KERNEL = os.environ.get("BEDROCK_KERNEL")
INITRD = os.environ.get("BEDROCK_INITRD")
REQUIRE = os.environ.get("BEDROCK_REQUIRE_VM") == "1"
AVAILABLE = bool(KERNEL and INITRD and os.path.exists("/dev/kvm"))

pytestmark = pytest.mark.skipif(
    not AVAILABLE and not REQUIRE, reason="butuh KVM + kernel + initrd")


def scenario(tmp_path, scn, timeout):
    vm = QemuVM(KERNEL, INITRD, workdir=str(tmp_path),
                extra_cmdline=f"bedrock.scn={scn}")
    m = Monitor(vm)
    m.issue("a", "VALID")
    try:
        reason = run_supervised(m, "a", Broker(["ping"]), vm.sock_path("a"), timeout)
        assert vm._procs() == {}
        assert vm.list() == set()
        assert m.ledger.events("a") == ["ADMIT", "START", "DESTROY"]
        return reason
    finally:
        for r in list(vm.list()):
            vm.destroy(r)


@pytest.mark.parametrize("scn", ["flood", "oversize", "garbage"])
def test_hostile_guest_is_destroyed(tmp_path, scn):
    assert scenario(tmp_path, scn, timeout=40) == "DESTROY"


def test_silent_guest_hits_wall_clock_limit(tmp_path):
    assert scenario(tmp_path, "silent", timeout=12) == "TIMEOUT"
