# BEDROCK — Threat Model & Invariants (Fase 0)

Status: DRAFT. Belum dieksekusi, belum diverifikasi.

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

| Invarian | Status |
|---|---|
| I1-I11 | SPEC |

## 7. Fase 4c: pemisahan proses QEMU (TCB bertambah)
- Peluncur berhak `bedrock-launch` (root, tetap, argumen divalidasi) dan aturan sudoers grup `bedrock`: bug di sini = root di host. Masuk TCB.
- QEMU jalan sebagai uid `bedrock-vm` di unit systemd transien: tanpa capability, jaringan privat, filesystem read-only, hanya /dev/kvm, seccomp, batas memori/proses/CPU/waktu ditegakkan kernel (A1, A2, A5, I9).
- Monitor harus anggota grup `bedrock` (baca log, sambung soket). Anggota grup itu bagian TCB.
- Batas diakui: satu uid untuk semua run; antar-run dipisah oleh namespace per unit (poin berikut), bukan oleh uid. Eksploit kernel atau KVM tetap di luar cakupan (bagian 3).
- Pembatasan sudoers ke peluncur belum diuji di CI (runner punya sudo penuh); hanya sintaksnya diperiksa `visudo -cf`.

- `QemuVM` (tanpa isolasi uid) hanya untuk pengembangan dan tes. Payload tak tepercaya wajib lewat `SystemdQemuVM`.
- State Monitor (ledger, anchor, kunci HMAC) wajib di direktori milik uid Monitor mode 0700. Jangan pernah bergrup `bedrock` dengan bit grup: grup itu juga grup utama uid VM.
- Antar-run (A4/T3): tiap unit punya PID namespace, IPC namespace, /dev/shm kosong read-only, dan hanya melihat direktori run miliknya (soket run lain tidak terjangkau). Butuh systemd >= 257 (PrivatePIDs). Terbukti oleh tes runtime dengan dua QEMU bersamaan.
