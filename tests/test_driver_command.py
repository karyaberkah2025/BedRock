from bedrock.drivers import QemuVM


def make(tmp_path, **kw):
    return QemuVM("/k", "/i", workdir=str(tmp_path), **kw)


def test_command_is_wrapped_with_hardening(tmp_path):
    cmd = make(tmp_path, log_limit=12345)._command("a")
    wrapper = cmd[:cmd.index("qemu-system-x86_64")]
    assert wrapper[0] == "prlimit"
    assert "--fsize=12345" in wrapper
    assert "--core=0" in wrapper
    assert "--nofile=512" in wrapper
    assert "setpriv" in wrapper and "--no-new-privs" in wrapper


def test_command_keeps_network_disabled_and_kvm(tmp_path):
    cmd = make(tmp_path)._command("a")
    assert cmd[cmd.index("-nic") + 1] == "none"
    assert "-enable-kvm" in cmd
    assert cmd[cmd.index("-name") + 1] == "bedrock-a"


def test_default_log_limit_is_one_mib(tmp_path):
    cmd = make(tmp_path)._command("a")
    assert "--fsize=1048576" in cmd
