from .channel import serve


def run_supervised(monitor, run, broker, sock_path, timeout=60):
    """Satu run penuh. VM SELALU dihancurkan (I5, I9), apa pun hasilnya.
    Mengembalikan alasan berhenti dari kanal: EOF, TIMEOUT, atau DESTROY."""
    monitor.admit(run)   # Denied/gagal create: tidak ada VM tersisa
    try:
        monitor.start(run)
        return serve(sock_path, broker, timeout)
    finally:
        monitor.finish(run)
