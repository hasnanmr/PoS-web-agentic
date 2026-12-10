# Wireframe Traceability — SME POS

This document links every wireframe screen in [`SME-POS-Wireframe.figcraft`](SME-POS-Wireframe.figcraft) to the user stories in [User-Stories-SME-Automation-Platform.md](../User-Stories-SME-Automation-Platform.md) and the tasks in [Task-Breakdown-SME-Automation-Platform.md](../Task-Breakdown-SME-Automation-Platform.md).

- **Baseline:** PRD v0.21 (web chat with a scoped AI agent in the MVP), US-001–US-066, T-001–T-148. Page 07 is the customer channel; pages 03 (WhatsApp) and 06 (table QR page) are kept for reference.
- **Open the file:** FigCraft (`figcraft SME-POS-Wireframe.figcraft`). PNG previews of each page are in [`previews/`](previews/).
- **Labels:** every screen on the canvas has a label above it in the form `Code · Name — US-xxx · T-xxx`, matching the tables below.
- **Fidelity:** low-to-mid fidelity wireframes. The colours follow the agreed reference (light sidebar, navy primary `#1E4FA3`, light-blue background `#F3F6FB`). Copy is in Bahasa Indonesia, as in the product.

## Pages

| Page | Contents | Preview |
|---|---|---|
| 00 · Sitemap & Flow | Sitemap per role, user flows A–H, and a story-to-screen coverage table | [00-sitemap-flow.png](previews/00-sitemap-flow.png) |
| 01 · Admin — Owner | O1–O20, O9c, O9d, O19b (Laporan Keuangan: O9 Cashflow, O18 Laba Rugi, O19 Nilai Stok, O20 Margin Menu) | [01-admin-owner.png](previews/01-admin-owner.png) |
| 02 · Admin — Staff Ops | S1–S12, S7b, S7c | [02-admin-staff.png](previews/02-admin-staff.png) |
| 03 · WhatsApp Customer (Phase 3, referensi) | W1–W12, A1–A2 — reference for the optional Phase 3 WhatsApp channel (T-148); not built in the MVP | [03-whatsapp-customer.png](previews/03-whatsapp-customer.png) |
| 04 · Mobile 360 | M1–M6, M5b–M5d | [04-mobile-360.png](previews/04-mobile-360.png) |
| 05 · Tablet Absensi Outlet | K0–K4 | [05-tablet-absensi.png](previews/05-tablet-absensi.png) |
| 06 · QR Meja Pelanggan (diganti page 07) | Q0–Q5, Q2a, S2 kartu order web — built in PR #47–#51; the customer screens are replaced by page 07 | [06-qr-meja-pelanggan.png](previews/06-qr-meja-pelanggan.png) |
| 07 · Web Chat Pelanggan | C1–C15 (customer web chat: outlet link + table QR, AI agent C9/C14/C15), C8b/C7b/C7c + S2b (QR meja masuk open bill, PRD v0.24) + their behaviour note, S2 kartu order web_online/web_table, O8 link outlet & QR, pratinjau link outlet (WhatsApp / IG DM card + 1200×630 image) and the "Bagikan link outlet" note (O2 strip, O3 row), behaviour notes | [07-web-chat-pelanggan.png](previews/07-web-chat-pelanggan.png) |
| 99 · Components | `Sidebar/Owner`, `Sidebar/Staff` (with the Thinker logo + name), "Logo Thinker · 2 opsi" (option 1 · Gelembung T chosen) | — |

## Screen → user story → task

### Owner (web admin)

| Screen | User stories | Tasks |
|---|---|---|
| O1 Login (invite-only) & Buat Bisnis | US-001, US-002, US-003, US-008 | T-006, T-010, T-011, T-024, T-066 |
| O2 Dashboard — tab Ringkasan + strip "Link pesan online" (link outlet: Salin · Bagikan · Atur link & QR →) + keramaian (busy/quiet hours, busyness map, current crowd, item terlaris); header tabs Ringkasan · PO & Supplier; periode Hari ini · Minggu · Bulan · Rentang; kartu Revenue: "Food cost 34,9%" (v0.28), "Lihat laporan keuangan →" | US-007, US-032, US-033, US-056, US-074 | T-043, T-071, T-123, T-124, T-161 |
| O2b Dashboard — drawer detail Revenue / Order (dari tile Revenue, tile Order, bar Order per jam, baris Item terlaris): ringkasan, per outlet, daftar order → S3 | US-032, US-056 | T-071, T-124 |
| O3 Bisnis & Outlet (Umum: baris "Link pesan" — Salin · Bagikan; PB1, payment mode + "Order QR meja" (hanya saat Open bill: Masuk open bill · staf terima dulu / Bayar dulu via QRIS), QRIS, cash drawers, attendance tablets, grace period) | US-002, US-017, US-018, US-019, US-020, US-053, US-055, US-067 | T-011, T-014, T-039, T-066, T-118, T-121, T-152 |
| O4 Staf & Akses (staff invitation, access matrix) | US-003, US-033 | T-006, T-012, T-013, T-066 |
| O5 Menu, Add-on & Harga Outlet (+ catatan: placeholder form grup add-on, item tanpa grup, data contoh outlet demo) | US-002, US-005, US-008 | T-016, T-017, T-018, T-051, T-066 |
| O6 Resep & Bahan (tabs Resep menu · Bahan setengah jadi · Daftar bahan · Harga bahan · Threshold per outlet; picker labels prep items "· setengah jadi") | US-006, US-007 | T-019, T-021, T-022, T-066, T-150 |
| O6b Resep & Bahan — tab Bahan setengah jadi (resep 1 batch dari bahan baku, hasil per batch, dipakai di menu, simulasi produksi per outlet) | US-006 | T-150 |
| O6c Resep & Bahan — tab Harga bahan (owner; per outlet: stok, harga pokok rata-rata per kg/L/pcs, sumber harga terakhir, "Belum ada harga", ✎ Ubah / isi harga kapan saja, "Simpan harga") | US-069 | T-156 |
| O7 Rekomendasi (owner's picks & tags) | US-028, US-029 | T-073, T-074 |
| O8 Meja & Aturan Reservasi (+ table QR: unduh / ganti token; link outlet & QR from page 07; the "tujuan QR" choice is removed) | US-013, US-022, US-063 | T-054, T-057, T-136, T-147 |
| O9 Laporan Keuangan — tab Cashflow (tabs Cashflow · Laba Rugi · Nilai Stok · Margin Menu; strip "Di luar kas keluar": hutang supplier + uang muka PO per hari ini; pengeluaran Per outlet / Per kategori; kartu Saldo kas & bank per akun (saldo awal, masuk, keluar, pindah, saldo akhir; ⇄ Pindah saldo, Kelola akun → O9d); Catat pengeluaran dengan Kategori* + Dibayar dari (laci / kas outlet / rekening); ↓ Unduh ▾ Excel/PDF) | US-030, US-031, US-032, US-070, US-071, US-077, US-076 | T-041, T-042, T-043, T-157, T-158, T-164, T-163 |
| O9d Akun kas & bank (dialog: kas tunai per outlet + rekening bank, saldo awal + tanggal, QRIS masuk ke, Pindah saldo, Sesuaikan saldo) | US-077 | T-164 |
| O9c Kategori pengeluaran (dialog dari O9b; 9 bawaan + Setor PB1 sistem + buatan owner; tambah, ganti nama, nonaktifkan, tanpa hapus) | US-070 | T-157 |
| O9b Pengeluaran (menu sidebar: pembayaran PO supplier — PO dibuka staf di S12, dibayar owner — disorot + pengeluaran langsung; KPI, per supplier, riwayat dengan chip sumber, Catat pengeluaran; filter Kategori, kartu per kategori, Kategori* + Dibayar dari di form, ⚙ Kategori → O9c; ↓ Unduh ▾ Excel/PDF) | US-031, US-057, US-058, US-070, US-076 | T-042, T-130, T-157, T-163 |
| O10 Laporan Cash Count (↓ Unduh ▾ Excel/PDF) | US-018, US-076 | T-040, T-102, T-163 |
| O11 Audit Log | US-004, US-016, US-021 | T-031, T-101 |
| O12 WhatsApp Setup & Template | US-002, US-008, US-015, US-036 | T-045, T-051, T-084, T-100 |
| O13 Dead-letter & Antrean Pesan | US-036, US-037, US-050 | T-081, T-112 |
| O14 Kehadiran Staf, Selfie & Koreksi | US-053, US-054 | T-118, T-119, T-122 |
| O15 Dashboard — tab PO & Supplier: Daftar PO (chip status, filter outlet + bulan milik tab), detail PO dengan alur, riwayat, sisa hutang, Daftar supplier, + Buka PO | US-031, US-057, US-058, US-059, US-060, US-061 | T-125, T-126, T-127, T-128, T-130 |
| O15 Daftar supplier (dialog from the PO & Supplier tab header; owner only: list, add, edit, deactivate, no delete) | US-057 | T-126, T-130 |
| O16 Buka PO (owner dari Dashboard › PO & Supplier; staf memakai S12 dengan form yang sama; skema bayar mundur / bayar di muka, item bahan atau teks bebas) | US-057 | T-126, T-130 |
| O18 Laporan Keuangan — tab Laba Rugi (KPI pendapatan, laba kotor, biaya, laba bersih; laporan laba rugi dengan chip Sementara/Final; kartu Posisi usaha per hari ini (kas & bank + stok + uang muka PO − hutang − PB1); Dibanding bulan lalu; menu ↓ Unduh Excel/PDF terbuka) | US-075, US-071, US-077, US-076 | T-162, T-158, T-164, T-163 |
| O19 Laporan Keuangan — tab Nilai Stok (nilai hari ini / akhir bulan / per outlet, waste & selisih stok Rp per bahan · outlet · staf, mutasi nilai stok, Tutup buku dengan ceklis (termasuk opname belum dicek) + riwayat; ↓ Unduh Excel/PDF) | US-072, US-073, US-076 | T-159, T-160, T-163 |
| O19b Cek stok opname (dialog owner: selisih per bahan + Rp, flag besar, Sesuai / Perlu ditindaklanjuti + catatan; tidak menahan) | US-072 | T-159 |
| O20 Laporan Keuangan — tab Margin Menu (per outlet: harga, HPP per porsi, margin, food cost %, terjual, laba kotor; add-on per baris; HPP belum lengkap; target food cost; food cost per bulan; rincian resep; target food cost bawaan 35% ✎ diubah owner; ↓ Unduh Excel/PDF) | US-074, US-076 | T-161, T-163 |
| O17 Dashboard — tab PO & Supplier, kartu di atas O15: Ringkasan PO (bulan), Pembayaran supplier (hutang per hari ini, termasuk angka KPI lama O15), PO ada selisih (tutup dengan catatan, owner saja) + dialog Catat pembayaran | US-058, US-059, US-061 | T-128, T-130 |

### Staff (web admin)

| Screen | User stories | Tasks |
|---|---|---|
| S1 Counter / POS (dine-in, takeaway) | US-011, US-018, US-019, US-020, US-034 | T-038, T-067 |
| S1 · Popup Pembayaran — Cash (uang diterima → kembalian) & QRIS (gambar QRIS → bukti bayar); also used by S5 Tutup bill / Bayar sisa and by S5a for one split part (cash: "Bayar bagian N · Cash"; QRIS: S5b). Order / bill completes only on "Pembayaran selesai" | US-018, US-020, US-034 | T-038, T-067, T-068 |
| S2 Order Board | US-013, US-014, US-015, US-016 | T-030, T-031, T-068 |
| S3 Detail Order & Reversal | US-004, US-016, US-021 | T-031, T-032, T-068 |
| S4 Review Pembayaran QRIS | US-017, US-021 | T-036, T-037, T-068 |
| S5 Open Bills (+ "⇄ Split per item"; bayar penuh atau split) | US-013, US-020, US-064 | T-033, T-068, T-138 |
| S5a Split bill per item (dialog dari S5: pilih item / porsi, bagian lunas + "Batalkan…", total bagian dengan PB1 kumulatif, sisa, Cash / QRIS → popup S1) | US-064, US-020 | T-137, T-138 |
| S5b Popup Pembayaran QRIS untuk satu bagian (QRIS statis, item + PB1 + total bagian saja, "ketik nominal tepat", checklist cek mutasi merchant, "Pembayaran selesai · bagian N") | US-064 | T-137, T-138 |
| S5c Open Bills setelah split sebagian (sisa di kartu, item lunas bertanda bagian, Sudah dibayar / Sisa, daftar bagian + "Batalkan…", "Bayar sisa", "Split lagi") | US-064, US-020 | T-137, T-138 |
| S6 Reservasi & Meja (today) | US-024, US-026, US-027 | T-062, T-063, T-064, T-070 |
| S6b Reservasi & Meja — meja terisi dari pesanan / open bill (bar teal "sejak HH:MM"), "Kosongkan meja" per baris + detail dengan alasan opsional, booking hari ini di meja terisi ditandai merah (FR9.11, PRD v0.25) | US-068, US-027 | T-149, T-153 |
| S7 Stok & Pergerakan (Restock wajib "Harga beli per <satuan>" + total, harga tampil di riwayat; + tombol "+ Catat produksi" di header dan tipe Produksi; bahan setengah jadi berlabel "· setengah jadi"; menu terdampak "lewat <bahan setengah jadi>"; tombol "☑ Stok opname" → S7c; nilai Rp waste/adjustment di riwayat hanya owner) | US-006, US-007, US-069, US-072, US-073 | T-020, T-022, T-069, T-150, T-156, T-159, T-160 |
| S7b Stok — Catat produksi bahan setengah jadi (dibuka dari "+ Catat produksi" atau chip Produksi; jumlah batch, hasil, bahan baku terpakai, riwayat produksi/pakai; + tombol "☑ Stok opname") | US-006 | T-150, T-159 |
| S7c Stok — Stok opname (staf & owner; sistem vs fisik per bahan, kosong = dilewati, selisih jadi adjustment "opname", bahan setengah jadi tidak bisa lebih; nilai Rp hanya owner; riwayat dengan status "Menunggu dicek owner" / "Dicek owner") | US-072, US-073 | T-159, T-160 |
| S8 Shift Kasir & Blind Count | US-018, US-030 | T-039, T-040, T-070 |
| S9 Absensi Saya (own history and selfies; no clock-in here) | US-053 | T-116, T-117, T-122 |
| S10 Purchase Order outlet (staf: daftar PO outlet, buka PO, status bayar hanya baca) | US-057, US-060 | T-126, T-130 |
| S11 Cross-check barang datang vs PO (qty PO / diterima / datang sekarang / sisa, ada selisih, Tutup PO) | US-060 | T-127, T-130 |
| S12 Buka PO (staf; outlet yang ditugaskan, langsung terbuka tanpa persetujuan) — same form as O16 | US-057 | T-126, T-130 |

### Customer (WhatsApp) — Phase 3 reference, not built in the MVP

| Screen | User stories | Tasks |
|---|---|---|
| W1 Menu utama (list message) | US-009 | T-049, T-050 |
| W2 Katalog & keranjang | US-008, US-010 | T-051, T-052 |
| W3 Add-on setelah cart | US-011 | T-052 |
| W4 Pickup / Delivery | US-012 | T-053 |
| W5 Ringkasan & Confirm (+ sold out) | US-011, US-014, US-019 | T-027, T-028, T-053 |
| W6 Pembayaran QRIS & bukti bayar | US-017, US-021 | T-034, T-036 |
| W7 Notifikasi status & pembatalan (templates) | US-015, US-017, US-021 | T-034, T-055, T-084 |
| W8 Order dari QR meja | US-013, US-020 | T-033, T-054 |
| W9 Rekomendasi + AI (MVP, 30-second fallback) | US-028, US-029, US-052 | T-073, T-074, T-115 |
| W10 Reservasi meja | US-023, US-025 | T-060, T-061 |
| W11 Reservasi Saya (cancel / reschedule) | US-025 | T-061 |
| W12 Consent membership & Data Saya | US-039, US-040, US-041 | T-076, T-077, T-106 |
| A1 Order teks bebas oleh AI (Phase 2) | US-042 | T-087, T-091 |
| A2 Reservasi teks bebas oleh AI (Phase 2) | US-043 | T-088, T-091 |

### Mobile 360 px

| Screen | User stories | Tasks |
|---|---|---|
| M1 Order Board | US-016, US-035 | T-068, T-072 |
| M2 Counter | US-034, US-035 | T-067, T-072 |
| M3 Open Bill (+ "⇄ Split per item") | US-020, US-035, US-064 | T-068, T-072, T-138 |
| M3a Split bill per item (mobile, sama dengan S5a, bar bawah "Bayar bagian …") | US-064, US-035 | T-138 |
| M3b Bayar bagian dengan QRIS (mobile, bottom sheet sama dengan S5b) | US-064, US-035 | T-138 |
| M4 Reservasi hari ini | US-026, US-027, US-035 | T-070, T-072 |
| M4b Reservasi hari ini — kartu meja terisi di atas daftar dengan "Kosongkan meja", booking di meja terisi ditandai (sama dengan S6b) | US-068, US-035 | T-153 |
| M5 Stok (bar "☑ Stok opname" dan "+ Catat produksi" di atas bar bawah "+ Catat pergerakan") | US-006, US-007, US-035, US-072 | T-069, T-072, T-159 |
| M5b Catat produksi (mobile, sama dengan S7b) | US-006, US-035 | T-150 |
| M5c Catat pergerakan — Restock dengan harga beli wajib (mobile, form sama dengan S7) | US-069, US-006, US-035 | T-156 |
| M5d Stok opname (mobile, sama dengan S7c; chip Belum dihitung, satu kartu per bahan) | US-072, US-035 | T-159 |
| M6 Absensi Saya (own history) | US-035, US-053 | T-072, T-117 |

### Outlet attendance tablet

| Screen | User stories | Tasks |
|---|---|---|
| K0 Pairing tablet ke outlet | US-055 | T-121 |
| K1 Pilih nama staf | US-053, US-055 | T-116, T-117, T-121 |
| K2 Ambil selfie (required) | US-053 | T-117, T-122 |
| K3 Cek foto & simpan (+ first-use privacy notice) | US-053 | T-117, T-122 |
| K4 Berhasil + error states (camera, offline, already clocked in, revoked tablet) | US-053, US-055 | T-117, T-121 |

### Customer table QR web page (issue #44) — replaced by page 07

| Screen | User stories | Tasks |
|---|---|---|
| Q0 QR tidak berlaku (token diganti / tidak dikenal) | US-063 | T-134, T-135 |
| Q1 Scan QR meja — pilih cara pesan (Pesan di sini / Pesan via WhatsApp) | US-062, US-013 | T-134, T-135 |
| Q2 Menu (harga outlet, add-on, item habis; "bayar dulu via QRIS") | US-062 | T-134, T-135 |
| Q2a Pilih add-on (dari "+" di Q2: grup wajib / opsional, jumlah, "Tambah ke pesanan") | US-062 | T-134, T-135 |
| Q3 Pesanan kamu (catatan, nama opsional, PB1, "Pesan & bayar") | US-062 | T-134, T-135 |
| Q4 Bayar dengan QRIS outlet (QRIS statis, total, batas waktu, "Saya sudah bayar", batalkan) | US-062 | T-134, T-135 |
| Q5 Status pesanan (live: menunggu konfirmasi staf → disiapkan → siap; ditolak/batal + alasan) | US-062 | T-134, T-135 |
| S2 kartu order web (kolom Menunggu bayar: "Pelanggan bilang sudah bayar", Cek & konfirmasi lunas, Tolak) — drawn on page 06 | US-062 | T-135 |

### Customer web chat (page 07, PRD v0.20–v0.21)

| Screen | User stories | Tasks |
|---|---|---|
| C1 Sapaan & menu utama (link outlet `/o/<slug>`: Pesan, Rekomendasi, Reservasi, Reservasi Saya, Pesanan Saya) | US-009 | T-050, T-145 |
| C2 Menu (kartu per kategori, foto/placeholder, habis; tap kartu / "+ Tambah" → C3; stepper − n + setelah masuk keranjang, menu dengan add-on → C3c) & bar keranjang | US-010, US-008 | T-052, T-145 |
| C3 Sheet detail menu (bottom sheet): pilihan wajib (radio), add-on opsional (checkbox, maks n, habis redup), catatan dapur per item, stepper jumlah, "Tambah ke keranjang · Rp total" | US-011 | T-052, T-145 |
| C3b Sheet menu tanpa add-on: placeholder "Belum ada add-on untuk menu ini", catatan & jumlah tetap | US-011 | T-052, T-145 |
| C3c Sheet pesan lagi: tiap kombinasi (pilihan, add-on, catatan) di keranjang dengan stepper sendiri + "+ Pesan dengan pilihan lain" → C3 | US-011 | T-052, T-145 |
| C4 Keranjang, pickup/delivery & ringkasan (subtotal, PB1, ongkir, total) → Pesan & bayar | US-011, US-012, US-019 | T-027, T-053 |
| C5 Data pemesan (nama, HP tanpa OTP, alamat) + pemberitahuan privasi + "dari HP ini" | US-012, US-040, US-041 | T-053, T-076, T-077 |
| C6 Bayar QRIS statis + "Saya sudah bayar" + batas waktu (+ item habis saat pesan) | US-062, US-014, US-021 | T-028, T-036, T-034 |
| C7 Status pesanan live, link pesanan, Pesanan Saya (+ pembayaran ditolak) | US-015, US-062 | T-055, T-145 |
| C8 Dari QR meja `/t/<token>`: sapaan meja, nama saja, bayar dulu | US-013, US-009 | T-050, T-053, T-134 |
| C9 Rekomendasi: kartu pilihan owner/terlaris + AI (ack, fallback 30 detik) | US-028, US-029, US-052 | T-073, T-074, T-115 (kartu ✅ T-145; AI menyusul) |
| C10 Reservasi: orang → tanggal → jam → nama + HP + privasi → Cek lagi (+ batas 2 booking, maks party) | US-023, US-040 | T-058, T-060, T-076 |
| C11 Booking terkonfirmasi: kode booking, Tambah ke kalender (.ics), link | US-025 | T-061 |
| C12 Reservasi Saya: dari HP ini / kode booking + no HP; jadwal ulang, batal, cutoff | US-025 | T-061 |
| C13 Status & error dalam bahasa sehari-hari (link lama, QR diganti, tanpa QRIS, keranjang 2 jam, terlalu cepat / koneksi) | US-013, US-036, US-037, US-063 | T-141, T-145 |
| C14 Pesan teks bebas oleh agent AI → ringkasan dari quote → Pesan & bayar | US-042, US-066 | T-085, T-086, T-087, T-091 |
| C15 Reservasi teks bebas oleh agent AI (cek meja tersedia) + penolakan di luar lingkup | US-043, US-066 | T-085, T-086, T-088, T-091 |
| C8b QR meja di outlet open bill (O3 "Order QR meja: Masuk open bill"): sapaan "staf cek dulu, bayar di kasir", ringkasan subtotal + "masuk bill Meja 05", "Kirim pesanan" tanpa QRIS | US-013, US-067 | T-151, T-152 |
| C7b Status pesanan QR open bill: dikirim → diterima staf · masuk bill → disiapkan → siap → diantar; sebelum diterima "Menunggu staf…" + Batalkan; varian ditolak staf + alasan | US-015, US-067 | T-151, T-152 |
| C7c Bill meja dari QR: semua item di bill (kasir + QR), subtotal, PB1, total, sudah dibayar, sisa; bayar di kasir / split di kasir; order belum diterima terpisah; varian lunas | US-067, US-020 | T-151, T-152 |
| S2b Order Board kolom "Perlu diterima": kartu QR open bill (meja, nama, item, bill meja atau "buka bill baru", batal otomatis), Terima · masuk bill (CTA), Tolak (alasan wajib); takeaway QR tetap di Menunggu bayar; M1 tab yang sama | US-067, US-016 | T-151, T-152 |
| S2 Kartu order web (delivery/pickup dengan HP & alamat, meja tanpa HP) — page 07 | US-012, US-017, US-062 | T-146 |
| O8 Link outlet & QR (slug, QR outlet, QR meja; pilihan "tujuan QR" dihapus) — page 07 | US-063, US-013 | T-147, T-136 |
| Pratinjau link outlet (kartu WhatsApp / IG DM, gambar 1200×630) + catatan "Bagikan link outlet" (O2 strip, O3 baris) — page 07 | US-063 | T-147 |

Role-aware navigation (`Sidebar/Owner`, `Sidebar/Staff`) covers US-003 and US-033 through T-013 and T-072.

**Nav icons.** The sidebars and the mobile bottom nav draw placeholder glyphs (▦ ☰ ⊞ ▤ …). The app replaces them with line icons from `lucide-react`, one distinct icon per page so it can be spotted at a glance; the mapping lives in `admin/src/app/nav.ts` (`ROUTES[*].icon`). Labels, order and grouping still follow the wireframe.

| Menu | Icon | Menu | Icon |
|---|---|---|---|
| Dashboard | LayoutDashboard | Menu & Add-on | UtensilsCrossed |
| Order Board | ClipboardList | Resep & Bahan | ChefHat |
| Counter / POS | ShoppingCart | Rekomendasi | Star |
| Open Bills | ReceiptText | Laporan Cashflow | TrendingUp |
| Review Pembayaran | BadgeCheck | Pengeluaran | Wallet |
| Reservasi & Meja | CalendarClock | Laporan Cash Count | Banknote |
| Stok | Package | Audit Log | History |
| Purchase Order | Truck | Bisnis & Outlet | Building2 |
| Shift Kasir | Clock | Staf & Akses | Users |
| Absensi Saya | Fingerprint | Kehadiran Staf | UserCheck |
| Meja & Reservasi | Armchair | WhatsApp Setup | MessageCircle |

## User story → screens

Every MVP story has at least one screen, except the backend-only stories marked "—".

| Story | Screens |
|---|---|
| US-001 | O1 |
| US-002 | O1, O3, O5, O12 |
| US-003 | O1, O4, sidebars |
| US-004 | S3, O11 |
| US-005 | O5 |
| US-006 | O6, O6b, S7, S7b, M5, M5b, M5c |
| US-007 | O6, S7, M5, O2 |
| US-008 | O1, O5, C2 |
| US-009 | C1, C8 |
| US-010 | C2 |
| US-011 | C3, C4, S1 |
| US-012 | C4, C5, S2 (page 07) |
| US-013 | C8, C13, O8 |
| US-014 | C4, C6, S2 |
| US-015 | C7, S2 |
| US-016 | S2, S3, O11, M1 |
| US-017 | C6, C7, S2 (page 07), S4, O3 |
| US-018 | S1, S8, O3, O10 |
| US-019 | O3, S1, C4 |
| US-020 | S5, S5a, S1, O3, M3 |
| US-021 | S3, S4, C6, O11 |
| US-022 | O8 |
| US-023 | C10 |
| US-024 | S6 |
| US-025 | C11, C12 |
| US-026 | S6, M4 |
| US-027 | S6, M4 |
| US-028 | O7, C9 |
| US-029 | C9, O7 |
| US-030 | O9, S8 |
| US-031 | O9, O9b, O15 |
| US-032 | O2, O2b, O9 |
| US-033 | O2, O4, sidebars |
| US-034 | S1, M2 |
| US-035 | M1–M6 |
| US-036 | C13, O13 |
| US-037 | C13, O13 |
| US-038 | — (tenant isolation, backend: T-005, T-015, T-113) |
| US-039 | C5 (data location shown in the privacy notice) |
| US-040 | C5, C8, C10 |
| US-041 | C5 |
| US-049 | — (hosting: T-079, T-105, T-108, T-109, T-114) |
| US-050 | O13 |
| US-051 | — (scheduled jobs: T-104; the results show in C6/C7, S6 and O14) |
| US-052 | C9 |
| US-053 | K1–K4, S9, M6, O3 |
| US-054 | O14 |
| US-055 | K0, K1, K4, O3 |
| US-056 | O2 |
| US-057 | S12, O16, O15, S10 |
| US-058 | O15, O17 |
| US-059 | O15, O17, S10 |
| US-060 | S11, S10, O15 |
| US-061 | O15, O17 |
| US-062 | C6, C7, S2 (page 07), S4 |
| US-063 | O8 (page 07), C13 |
| US-064 | S5, S5a, S5b, S5c, M3, M3a, M3b |
| US-042 | C14 |
| US-043 | C15 |
| US-065 (Phase 3) | W1–W12 (reference) |
| US-066 | C14, C15 |
| US-069 | O6c, S7, M5c |
| US-070 | O9, O9b, O9c |
| US-071 | O9, O18 |
| US-077 | O9, O9d, O18 |
| US-072 | O19, O19b, S7, S7b, S7c, M5, M5d |
| US-073 | O19, S7, S7c |
| US-074 | O20, O2 |
| US-075 | O18 |
| US-076 | O9, O9b, O10, O18, O19, O20 |
| US-044, US-045 (Phase 2) | Not drawn yet |
| US-046–US-048 (Phase 3) | Not drawn yet |

## UI tasks → screens

Tasks that build a screen or a WhatsApp flow, and where to find them.

| Task | Screens |
|---|---|
| T-139 Web chat wireframes | C1–C15, S2 and O8 on page 07 |
| T-050 Main menu (outlet link / table QR) | C1, C8 |
| T-052 Menu cards, add-ons, notes, cart | C2, C3, C3b, C3c |
| T-053 Summary, pickup/delivery, details, Pesan & bayar | C4, C5, C8 |
| T-054 Table QR token | C8, O8 |
| T-134 Public table API (token-scoped) | C8, C6, C7, C13 |
| T-141 Public outlet API (slug-scoped) | C1–C7, C10–C13 |
| T-135 Customer table web page (replaced by T-145) | Q0–Q5, Q2a, S2, S4 |
| T-136 Table QR download, replace token | O8 |
| T-147 Outlet slug + outlet QR | O8 (page 07) |
| T-036 Payment step + Saya sudah bayar | C6, S4 |
| T-034 Unpaid-order timeout | C6, C7, S2 |
| T-055 Status in chat, Pesanan Saya | C7 |
| T-145 Web chat frontend | C1–C15 |
| T-146 Staff side for web_online | S2 (page 07), S4 |
| T-060 Reservation flow in the web chat | C10 |
| T-061 Booking code, calendar file, Reservasi Saya | C11, C12 |
| T-066 Owner onboarding, settings, staff, menu, recipe, prices | O1, O3, O4, O5, O6 |
| T-067 Counter order screen | S1, M2 |
| T-068 Order board, payment review, reversal, open bills | S2, S3, S4, S5, M1, M3 |
| T-137 Split bill per item (domain + API) | S5, S5a, S5b, S5c, M3a |
| T-138 Split bill per item (admin UI) | S5, S5a, S5b, S5c, M3, M3a, M3b |
| T-069 Stock screens | S7, M5 |
| T-150 Prep items (bahan setengah jadi) | O6, O6b, S7, S7b, M5, M5b |
| T-156 Stock cost (harga pokok, atur harga) | O6c, S7, M5c |
| T-157 Expense categories and source of money | O9, O9b, O9c |
| T-158 Supplier debt on cashflow + Posisi usaha | O9, O18 |
| T-159 Stock value, stok opname (+ owner check), month close | O19, O19b, S7, S7b, S7c, M5, M5d, sidebar Laporan Keuangan |
| T-160 Waste and stock differences in rupiah | O19, S7, S7c |
| T-161 HPP, margin per menu, food cost | O20, O2 |
| T-162 Laporan Laba Rugi | O18 |
| T-163 Download financial reports (Excel/PDF) | O9, O9b, O10, O18, O19, O20 |
| T-164 Cash and bank accounts | O9, O9d, O18 |
| T-057 Tables and reservation rules | O8 |
| T-062, T-063, T-064 Staff reservation board, walk-ins, no-show hold (Wave 6) | S6, M4 |
| T-070 Reservation/table view and cashier shift | S6, S8, M4 |
| T-071 Owner dashboard | O2, O2b |
| T-128 Dashboard PO figures (tab PO & Supplier) | O17, O15 |
| T-130 PO screens | O15, O16, O17, S10, S11, S12 |
| T-123, T-124 Busyness queries and dashboard views | O2 |
| T-072 Role-aware navigation, 360 px responsive | sidebars, M1–M6 |
| T-073 Owner picks, best sellers | O7, C9 |
| T-074 Recommendation cards + add to cart | C9 |
| T-115 Agent gateway + AI recommendations | C9 |
| T-076 Privacy step | C5, C8, C10 |
| T-077 Device-only prefill | C5 |
| T-100 Per-outlet WhatsApp onboarding (Phase 3) | O12 |
| T-101 Audit log screen | O11 |
| T-102 Cash count report | O10 |
| T-112 Dead-letter visibility and replay | O13 |
| T-116 Attendance domain (tablet session, selfie required) | K1, S9 |
| T-117 Attendance tablet screens + staff own history | K1–K4, S9, M6 |
| T-118 Missing clock-out flag + grace-period setting | O3, O14, S9 |
| T-119 Owner attendance report, selfies and corrections | O14 |
| T-121 Outlet attendance tablet pairing and device session | K0, K4, O3 |
| T-122 Selfie storage, signed links, 45-day deletion | K2, K3, O14, S9 |
| T-087 Free-text ordering (agent) | C14 |
| T-088 Free-text booking (agent) | C15 |
| T-091 Agent scope and guardrails | C14, C15 |

## Decisions reflected in the wireframes

- Counter orders are **dine-in or takeaway** only; "walk-in" appears only as table occupancy for guests without a reservation (S6, M4).
- The customer channel is the **web chat** on page 07 (PRD v0.20): one chat page from the outlet link and the table QR, buttons for every step, all web orders paid first with static QRIS, statuses in the chat, no messages outside it. WhatsApp (page 03) is a Phase 3 reference.
- AI in the MVP is one **scoped agent** (PRD v0.21, FR6.6): recommendations (C9), free-text orders (C14), and free-text bookings (C15) for this outlet only, with read-only tools (menu, stock, table availability, quote), at most 4 tool calls / 30 seconds per message, off-topic requests declined with the main menu. Customers answer in plain words ("keju"). Orders and bookings are created only when the customer taps Pesan & bayar / Konfirmasi booking.
- Every customer-facing message, errors included, is friendly everyday Bahasa Indonesia: no error codes, paths, tokens, or technical terms (C13).
- Staff accounts are **invite-only**; there is no public sign-up (O1, O4).
- Attendance is recorded only on the outlet's paired tablet (K0–K4): the staff member taps their name and takes a required selfie, so they must be at the outlet. Staff phones and the admin app only show their own history (S9, M6). No PIN is needed. Selfies are private, visible to the owner and the staff member, and deleted after 45 days; staff cannot delete them (the owner can, through the API).
- All purchase-order screens for the owner live in their own Dashboard tab **PO & Supplier** (issue #16): O17 cards on top, the O15 list and detail below, Buka PO (O16) and Daftar supplier from the tab header. The tab has its own outlet + month filter (PRD v0.15). The month applies only to Ringkasan PO (by PO open date, FR3.12). Pembayaran supplier and PO ada selisih always show every PO that needs action (FR3.11). The list uses the status chips (FR3.10), and a Ringkasan figure opens it with exactly those POs. Each number appears once: the old O15 KPI row was merged into O17's Pembayaran supplier card. Pengeluaran (O9) is for expenses only. Staff keep S10–S12.
- S6 / M4 add a **Selesai** action for seated reservations and walk-ins (US-026 "completed"; not drawn on the canvas, approved by the product owner on 2026-11-19) so the table is freed when the guests leave. The canvas should get the button in the next wireframe pass.
- *(Superseded by page 07, PRD v0.20: the QR always opens the web chat and the QR target setting is gone.)* The table QR opens the Thinker web page `/t/<token>`, not WhatsApp directly (issue #44, PRD v0.18). From one printed QR the customer orders on the web (Q2–Q4, channel `web_table`) or continues in WhatsApp (W8, `whatsapp_table`). Web orders are always **paid first with the outlet's static QRIS**: the customer taps "Saya sudah bayar" (no screenshot) and staff confirm in S2/S4 against the merchant account; web orders never join the table's open bill and the page shows only the phone's own orders (no table bill, so no bill code). The owner picks web + WhatsApp, web only, or WhatsApp only on O8; while WhatsApp isn't connected the QR always goes to the web page. Online payment (#43) later replaces the static QRIS + staff confirmation.
- Open bills can be **split per item** (issue #42, PRD v0.19): staff only (S5a, M3a); the table QR web page still shows no bill. PB1 per part is cumulative (PB1 on everything paid so far minus PB1 already paid), so the parts add up to the bill total; a paid part is undone only with a reason while the bill is open.
- **Laporan Keuangan** (PRD v0.28, issues #129–#134): the owner sidebar item Laporan Cashflow is renamed Laporan Keuangan and opens four tabs: Cashflow (O9), Laba Rugi (O18), Nilai Stok (O19), Margin Menu (O20); no new sidebar lines. Cashflow stays cash-based; Laba Rugi uses HPP (stock used) instead of PO payments, so supplier payments for stock are never costs. Posisi usaha sits on O18 and is always as of today, including cash and bank balances (O9 card, O9d accounts with opening balances). Stok opname is a separate screen (S7c, M5d) open to staff, who never see rupiah; the owner checks staff counts afterwards (O19b) without blocking anything; tutup buku lives on O19, per business, in order, not reopenable.
- A forgotten clock-out is flagged "perlu dikoreksi" 1 hour after closing time (default) without inventing a time; the owner checks selfies and corrects the record with a required reason (O14).

## Open points

- Busy, quiet, and crowded thresholds on O2 are placeholders. T-123 uses busy ≥ 130% and quiet ≤ 60% of the average orders per opening hour, and crowd Ramai at ≥ 75% of tables occupied, Sepi at ≤ 30% (constants in `backend/app/core/dashboard.py`); the product owner can still change them.
- Phase 2 screens for US-044 (FAQ, upsell) and US-045 (forecast, restock suggestions), and all Phase 3 screens, are not drawn yet.
