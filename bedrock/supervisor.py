from .channel import serve


def run_supervised(monitor, run, broker, sock_path, timeout=60, watch=None):
    """Satu run penuh. VM SELALU dihancurkan (I5, I9), apa pun hasilnya.
    Mengembalikan alasan berhenti: EOF, TIMEOUT, atau DESTROY.
    Jika driver punya log_exceeded(), log yang melewati batas memutus run."""
    monitor.admit(run)
    try:
        monitor.start(run)
        return serve(sock_path, broker, timeout, watch)
    finally:
        monitor.finish(run)
