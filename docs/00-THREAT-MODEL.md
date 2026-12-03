# BEDROCK — Threat Model & Invariants (Fase 0)

Status: DRAFT. Sebagian invarian telah diuji; status dan batas bukti dirinci di bagian 6. Ini bukan klaim keamanan menyeluruh atau kesiapan produksi.

## 1. Aset yang dilindungi
- A1: host, kunci, dan rahasia di luar sandbox
- A2: integritas ledger bukti
- A3: data dan canary di luar sandbox
- A4: isolasi antar run
- A5: ketersediaan host (tidak bisa dihabiskan satu run)

## 2. Aktor
- T1: payload/agen jahat di dalam VM (internal)
- T2: pihak luar yang memengaruhi payload (prompt injection, dependency berbahaya)
- T3: run lain yang jahat
- T4: operator yang salah konfigurasi

## 3. Di luar cakupan (diakui, bukan diklaim aman)
- 0-day hypervisor atau CPU, side channel perangkat keras
- Host yang sudah dikuasai penyerang
- Supply chain komponen Monitor sendiri

## 4. Batas kepercayaan
- TCB (dipercaya): Monitor, Broker, Ledger, Verifier (semua di luar VM)
- Tidak dipercaya: semua yang berjalan di dalam VM

## 5. Invarian
- I1 Tidak ada otoritas ambient: efek hanya lewat kanal Broker.
- I2 Default tolak: permintaan tanpa capability valid ditolak.
- I3 Admission: payload tidak jalan sebelum sertifikat valid. UNKNOWN = DENY.
- I4 Satu run satu VM, tanpa state bersama antar run.
- I5 Setiap run berakhir DESTROYED. Tidak ada jalur kembali ke RUNNING.
- I6 Ledger hanya bisa ditambah, tidak bisa diubah dari dalam VM, urutan event valid.
- I7 Tidak ada rahasia (token, kunci) yang pernah masuk ke VM.
- I8 Egress jaringan default tolak, hanya lewat Broker.
- I9 Batas CPU, memori, waktu, dan kuota. Melebihi batas = DESTROY.
- I10 Crash di titik mana pun: saat recovery, run yang tidak jelas dihancurkan, tidak pernah dilanjutkan.
- I11 Status tidak diketahui dicatat UNKNOWN, tidak pernah diubah jadi PASS.

## 6. Aturan bukti
Tiap invarian wajib punya (a) tes yang GAGAL jika lapisannya dicabut, dan (b) status:
SPEC | MODEL-CHECKED | TESTED | NOT RUN.

Makna status:
- SPEC: baru dinyatakan dalam spesifikasi; belum ada bukti eksekusi.
- MODEL-CHECKED: model checker dijalankan dan hasilnya tersedia. Tidak ada invarian yang mendapat status ini pada revisi ini.
- TESTED: tes yang relevan berjalan dan lulus pada baseline CI saat ini; bukti sabotase dicatat bila lapisan terkait memang disabotase. Status ini hanya mencakup assertion yang disebut, bukan semua kemungkinan serangan.
- NOT RUN: bagian penting dari klaim invarian belum diuji end-to-end. Tes komponen yang disebut adalah bukti parsial, bukan pengganti uji yang belum dijalankan.

Hasil baseline terkini: lihat run CI terakhir di main (jumlah tes sengaja tidak ditulis di sini agar tidak usang). Hasil CI bukan model-checking.

| Invarian | Tes dan bukti yang tersedia | Status | Batas cakupan / catatan |
|---|---|---|---|
| I1 — Tidak ada otoritas ambient; efek hanya lewat Broker | `tests/test_qemu_broker.py::test_guest_requests_are_mediated_by_broker`; `tests/test_broker.py::test_default_deny_without_capability`; `tests/test_broker.py::test_unknown_op_denied_and_never_executed`; `tests/test_launcher.py::test_filesystem_network_devices_closed` | NOT RUN | Jalur permintaan melalui Broker dan pembatasan konfigurasi diuji. Belum ada kampanye adversarial yang membuktikan seluruh kemungkinan efek host tidak memiliki jalur bypass di luar Broker. |
| I2 — Default tolak | `tests/test_broker.py::test_default_deny_without_capability`; `tests/test_broker.py::test_unknown_op_denied_and_never_executed`; `tests/test_broker.py::test_capability_without_handler_refused`; `tests/test_cert.py::test_invalid_certificates_denied`; `tests/test_cert.py::test_no_verifier_fails_closed` | TESTED | Mencakup operasi tanpa capability, operasi tak dikenal, handler tidak terdaftar, sertifikat invalid, dan verifier yang tidak tersedia. |
| I3 — Admission hanya setelah sertifikat valid; UNKNOWN = DENY | `tests/test_cert.py::test_valid_certificate_admits`; `tests/test_cert.py::test_invalid_certificates_denied`; `tests/test_cert.py::test_old_certificate_rejected_after_restart`; `tests/test_lifecycle.py::test_unknown_or_missing_cert_denied` | TESTED | Menguji validasi MAC, policy, epoch, run, capability, dan kondisi UNKNOWN/missing. |
| I4 — Satu run satu VM tanpa state bersama antar-run | `tests/test_launcher.py::test_runs_are_isolated_from_each_other`; `tests/test_isolation_vm.py::test_concurrent_runs_cannot_see_each_other` | TESTED | Runtime dengan dua QEMU bersamaan memverifikasi direktori/socket, PID, /dev/shm, dan SysV IPC. Sabotase S1–S5 masing-masing terdeteksi; S1 menghasilkan procs=2, S2 membuat run B terlihat dan socket tersambung, S3 membocorkan canary /dev/shm, S4 membocorkan SysV IPC, S5 merusak akses tulis run QEMU. |
| I5 — Setiap run berakhir DESTROYED; tidak kembali RUNNING | `tests/test_lifecycle.py::test_happy_path_and_terminal`; `tests/test_lifecycle.py::test_crash_recovery_destroys_and_never_resumes`; `tests/test_isolation_vm.py::test_destroy_kills_unit_and_is_idempotent`; `tests/test_qemu_vm.py::test_destroy_really_kills_process` | TESTED | Menguji terminal state, penolakan start ulang, destroy unit, dan hilangnya proses. |
| I6 — Ledger append-only, urutan event valid, dan tidak dapat diubah dari UID VM | `tests/test_file_ledger.py::test_tamper_in_middle_is_fatal`; `tests/test_file_ledger.py::test_deleted_line_is_fatal`; `tests/test_anchor.py::test_clean_truncation_detected`; `tests/test_anchor.py::test_tampered_anchor_detected`; `tests/test_isolation_state.py::test_vm_user_cannot_reach_monitor_state_or_process[dir755]` | TESTED | C1 membuktikan read/append ledger menjadi ALLOWED ketika mode ledger disabotase; C2 membuktikan read anchor menjadi ALLOWED saat mode anchor dilonggarkan. Kedua tes runtime gagal pada sabotase dan restore kembali hijau. Tidak mengklaim perlindungan terhadap host/root yang sudah dikuasai. |
| I7 — Rahasia tidak pernah masuk ke VM | `tests/test_isolation_state.py::test_vm_user_cannot_reach_monitor_state_or_process[dir700]`; `tests/test_isolation_state.py::test_vm_user_cannot_reach_monitor_state_or_process[dir755]` | NOT RUN | Tes parsial menolak akses UID VM ke file key, ledger/anchor, `/proc/<pid>/environ`, dan file descriptor proses Monitor. Belum ada pemeriksaan end-to-end yang membuktikan rahasia tidak pernah masuk ke guest memory, command line, initrd, perangkat, atau log. Pemeriksaan `open_mem`/ptrace bukan kontrol positif karena Yama menolaknya bahkan untuk UID yang sama. |
| I8 — Egress jaringan default tolak; akses yang diizinkan hanya lewat Broker | `tests/test_launcher.py::test_filesystem_network_devices_closed`; `tests/test_isolation_vm.py::test_qemu_has_private_network_namespace`; `tests/test_qemu_vm.py::test_guest_boots_without_network_and_is_destroyed`; `tests/test_qemu_broker.py::test_guest_requests_are_mediated_by_broker` | NOT RUN | Konfigurasi AF_UNIX-only, NIC none, dan namespace jaringan privat diuji. Belum ada tes adversarial end-to-end dari guest yang mencoba egress langsung ke host/jaringan eksternal sambil memastikan hanya Broker yang dapat memberi efek. |
| I9 — Batas CPU, memori, waktu, dan kuota; pelanggaran menghancurkan run | `tests/test_launcher.py::test_kernel_enforced_resource_limits`; `tests/test_isolation_vm.py::test_kernel_enforces_limits_on_running_unit`; `tests/test_isolation_vm.py::test_unit_has_wall_clock_limit` | TESTED | Memori, pids, CPU, dan RuntimeMax diuji pada unit/runtime. Pada fase sebelumnya sabotase MemoryMax, TasksMax, dan CPUQuota terdeteksi oleh tes terkait. |
| I10 — Crash/recovery: run ambigu dihancurkan, tidak dilanjutkan | `tests/test_lifecycle.py::test_crash_recovery_destroys_and_never_resumes`; `tests/test_lifecycle.py::test_orphan_vm_destroyed_on_recovery`; `tests/test_boot.py::test_boot_destroys_live_runs_and_orphans`; `tests/test_boot.py::test_crash_during_recovery_is_retried`; `tests/test_qemu_vm.py::test_orphan_vm_destroyed_after_monitor_restart` | TESTED | Menguji beberapa jalur crash, orphan, restart Monitor, dan retry recovery. Tidak mengklaim chaos test pada setiap instruksi atau setiap kemungkinan titik crash. |
| I11 — Status tidak diketahui dicatat UNKNOWN/ditolak, tidak diubah menjadi PASS | `tests/test_lifecycle.py::test_unknown_or_missing_cert_denied`; `tests/test_boot.py::test_replay_rejects_invalid`; `tests/test_boot.py::test_boot_refuses_inconsistent_ledger`; `tests/test_boot.py::test_verdict_before_restart_is_not_honored` | TESTED | UNKNOWN/missing verdict dan urutan replay yang invalid ditolak; verdict sebelum restart tidak diterima kembali. |

## 7. Fase 4c: pemisahan proses QEMU (TCB bertambah)
- Peluncur berhak `bedrock-launch` (root, tetap, argumen divalidasi) dan aturan sudoers grup `bedrock-ctl`: bug di sini = root di host. Masuk TCB.
- QEMU jalan sebagai uid `bedrock-vm` di unit systemd transien: tanpa capability, jaringan privat, filesystem read-only, hanya /dev/kvm, seccomp, batas memori/proses/CPU/waktu ditegakkan kernel (A1, A2, A5, I9).
- Monitor harus anggota grup `bedrock` (baca log, sambung soket) dan `bedrock-ctl` (pakai peluncur). Anggota kedua grup itu bagian TCB; uid VM hanya di `bedrock`.
- Batas diakui: satu uid untuk semua run; antar-run dipisah oleh namespace per unit (poin berikut), bukan oleh uid. Eksploit kernel atau KVM tetap di luar cakupan (bagian 3).
- Pembatasan sudoers diuji dengan user non-sudo sungguhan (`bedrock-mon` dan `bedrock-vm`); user runner CI sendiri tetap punya sudo penuh dan tidak diuji untuk itu.

- `QemuVM` (tanpa isolasi uid) hanya untuk pengembangan dan tes. Payload tak tepercaya wajib lewat `SystemdQemuVM`.
- State Monitor (ledger, anchor, kunci HMAC) wajib di direktori milik uid Monitor mode 0700. Jangan pernah bergrup `bedrock` dengan bit grup: grup itu juga grup utama uid VM.
- Antar-run (A4/T3): tiap unit punya PID namespace, IPC namespace, /dev/shm kosong read-only, dan hanya melihat direktori run miliknya (soket run lain tidak terjangkau). Butuh systemd >= 257 (PrivatePIDs). Terbukti oleh tes runtime dengan dua QEMU bersamaan.

- Hanya anggota grup `bedrock-ctl` (uid Monitor) yang boleh memakai peluncur lewat sudo; uid VM (grup `bedrock`) tidak. Sebelumnya sudoers memakai grup `bedrock`, yang juga grup utama uid VM, sehingga hanya NoNewPrivileges di unit yang mencegah uid VM memanggil peluncur (cacat rancangan, diperbaiki di 4c-3a). Sekarang dibuktikan oleh tes dengan user non-sudo sungguhan.

- Titik masuk produksi `bedrock.service.build_monitor` menolak start (fail closed) bila: berjalan sebagai root atau uid VM; direktori state atau file kunci bukan milik uid Monitor, symlink, atau izinnya terbuka untuk grup/other; kunci kurang dari 32 byte. Kunci anchor dan sertifikat diturunkan terpisah dari satu kunci induk. Belum dites: pemilik file milik uid lain (butuh root).

- Bukti runtime I1/I7/I8 (Fase 5b): argumen QEMU dibatasi allowlist (hanya serial ke file, soket Broker, tanpa disk/NIC/usb/9p); unit QEMU tidak bisa membuat soket AF_INET/AF_INET6/AF_NETLINK dan netns-nya hanya berisi loopback; rahasia Monitor (kunci induk, subkey, canary di environment) tidak muncul di log serial, cmdline QEMU, environ QEMU, maupun balasan Broker, dengan kontrol positif yang membuktikan pemindai bisa menemukan kebocoran. Batas: ini bukan bukti anti-escape QEMU/KVM (di luar cakupan, bagian 3).
