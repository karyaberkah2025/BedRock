import os
import socket
import threading

import pytest

from bedrock.broker import Broker
from bedrock.channel import serve
from bedrock.drivers import FakeVM
from bedrock.monitor import Monitor
from bedrock.supervisor import run_supervised


def listener(path):
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    srv.listen(1)
    return srv


def run_serve(path, uid, timeout=5):
    out = []
    t = threading.Thread(target=lambda: out.append(serve(path, Broker(["ping"]), timeout, None, uid)))
    t.start()
    return t, out


def test_matching_uid_is_accepted(tmp_path):
    path = str(tmp_path / "s")
    srv = listener(path)
    t, out = run_serve(path, os.getuid())
    conn, _ = srv.accept()
    conn.close()
    t.join(5)
    srv.close()
    assert out == ["EOF"]


def test_socket_owned_by_other_uid_is_refused_without_connecting(tmp_path):
    path = str(tmp_path / "s")
    srv = listener(path)
    srv.settimeout(1)
    t, out = run_serve(path, os.getuid() + 1)
    t.join(5)
    with pytest.raises(socket.timeout):
        srv.accept()
    srv.close()
    assert out == ["DESTROY"]


def test_symlink_to_a_socket_is_refused_without_connecting(tmp_path):
    real = str(tmp_path / "real")
    srv = listener(real)
    srv.settimeout(1)
    link = str(tmp_path / "link")
    os.symlink(real, link)
    t, out = run_serve(link, os.getuid())
    t.join(5)
    with pytest.raises(socket.timeout):
        srv.accept()
    srv.close()
    assert out == ["DESTROY"]


def test_peer_credential_mismatch_after_connect_is_refused(tmp_path, monkeypatch):
    from bedrock import channel
    monkeypatch.setattr(channel, "_peer_ok", lambda s, uid: False)
    path = str(tmp_path / "s")
    srv = listener(path)
    t, out = run_serve(path, os.getuid())
    conn, _ = srv.accept()
    t.join(5)
    conn.close()
    srv.close()
    assert out == ["DESTROY"]


def test_missing_socket_times_out_instead_of_failing(tmp_path):
    t, out = run_serve(str(tmp_path / "nope"), os.getuid(), timeout=1)
    t.join(5)
    assert out == ["TIMEOUT"]


class UidVM(FakeVM):
    def __init__(self, uid):
        super().__init__()
        self._uid = uid

    def run_uid(self, run):
        return self._uid


def supervised(tmp_path, uid):
    path = str(tmp_path / "s")
    srv = listener(path)
    srv.settimeout(1)
    m = Monitor(UidVM(uid))
    m.issue("a", "VALID")
    out = []
    t = threading.Thread(target=lambda: out.append(run_supervised(m, "a", Broker(["ping"]), path, 3)))
    t.start()
    return srv, t, out, m


def test_supervisor_passes_driver_uid_and_accepts_matching_peer(tmp_path):
    srv, t, out, m = supervised(tmp_path, os.getuid())
    conn, _ = srv.accept()
    conn.close()
    t.join(5)
    srv.close()
    assert out == ["EOF"]
    assert m.ledger.events("a") == ["ADMIT", "START", "DESTROY"]


def test_supervisor_refuses_socket_with_wrong_uid(tmp_path):
    srv, t, out, m = supervised(tmp_path, os.getuid() + 1)
    t.join(8)
    with pytest.raises(socket.timeout):
        srv.accept()
    srv.close()
    assert out == ["DESTROY"]
    assert m.ledger.events("a") == ["ADMIT", "START", "DESTROY"]
