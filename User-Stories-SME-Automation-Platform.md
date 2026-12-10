# User Stories — SME Business Automation Platform

Dokumen ini menerjemahkan `PRD-SME-Automation-Platform.md` menjadi backlog user story (baseline PRD v0.21: kanal pelanggan MVP adalah web chat dengan agent AI terbatas untuk pesan, rekomendasi, dan reservasi; WhatsApp pindah ke Phase 3). Acceptance criteria merujuk ke ID AC pada PRD; seluruh AC yang dirujuk wajib lulus sebelum story dianggap selesai.

## Konvensi

- **MVP** = Phase 0–1
- **P2** = Phase 2, agent layer
- **P3** = Phase 3, scale & expansion
- **Prioritas**: P0 wajib untuk rilis fase tersebut, P1 penting setelah alur utama stabil, P2 perluasan

## Epic A — Tenant, outlet, dan akses pengguna

### US-001 — Membuat bisnis

**Sebagai** pemilik UMKM, **saya ingin** membuat profil bisnis restoran atau cafe, **sehingga** saya dapat mengelola operasional bisnis dalam satu tenant.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Pemilik dapat memasukkan nama dan tipe bisnis `restaurant` atau `cafe`.
  - Sistem membuat tenant dan menetapkan pembuat sebagai owner.
  - Tipe `dropshipper` belum tersedia pada MVP.
- **Traceability:** FR1.1, AC1.1

### US-002 — Mengelola banyak outlet

**Sebagai** pemilik bisnis, **saya ingin** menambahkan dan mengonfigurasi beberapa outlet, **sehingga** setiap cabang dapat beroperasi dengan pengaturan lokalnya sendiri.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Setiap outlet memiliki alamat, jam buka, zona waktu, link outlet publik (`/o/<slug>`), meja, cash drawer, QRIS, pengaturan reservasi, PB1, mode pembayaran dine-in, dan biaya delivery flat sendiri.
  - Item menu, add-on, resep, dan owner's picks digunakan bersama oleh seluruh outlet; harga item dan opsi add-on diatur per outlet.
  - Perubahan pengaturan outlet A tidak memengaruhi outlet B.
- **Traceability:** FR1.2, FR2.10, AC1.2, AC2.11

### US-003 — Mengelola akun staf dan hak akses

**Sebagai** owner, **saya ingin** membuat, menugaskan, dan menonaktifkan akun staf, **sehingga** akses operasional dapat dikendalikan.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Hanya owner yang dapat membuat akun staf melalui email yang ditentukan owner.
  - Owner dapat menugaskan staf ke satu atau beberapa outlet dan menonaktifkannya.
  - Staf hanya melihat data outlet yang ditugaskan.
  - Owner-only actions ditolak untuk staf dan tidak mengubah data.
  - Sesi aktif staf yang dinonaktifkan segera ditolak.
  - Akun staf dibuat melalui undangan email Supabase Auth; penonaktifan memblokir login baru dan mencabut sesi aktif.
  - Pendaftaran publik dinonaktifkan; email yang tidak diundang owner tidak dapat membuat akun.
- **Traceability:** FR1.3–FR1.5, FR7.1–FR7.2, AC1.3–AC1.6, AC7.1

### US-004 — Audit reversal dan perubahan penting

**Sebagai** owner, **saya ingin** melihat siapa, kapan, dan mengapa suatu order dibalik atau statusnya diubah, **sehingga** operasional dapat diaudit.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Reversal tanpa alasan wajib ditolak.
  - Reversal menyimpan order, aktor, waktu, dan alasan.
  - Perubahan status order juga menyimpan status lama, status baru, aktor, dan waktu.
- **Traceability:** FR1.6, FR10.2, AC1.7, AC10.3

## Epic B — Menu, add-on, resep, dan stok

### US-005 — Mengelola menu dan harga per outlet

**Sebagai** owner, **saya ingin** mengelola menu, foto, deskripsi, add-on, dan harga per outlet, **sehingga** pelanggan melihat penawaran yang benar di setiap cabang.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Owner dapat menambah, mengubah, dan menghapus item menu, grup add-on, opsi add-on, dan harga outlet.
  - Foto dianjurkan tetapi opsional; item tanpa foto memakai placeholder.
  - Setiap grup add-on memiliki maksimal 10 opsi.
  - Grup dapat bersifat required/optional dan memilih satu atau beberapa opsi.
  - Harga dan ketersediaan mengikuti outlet tempat order dibuat.
- **Traceability:** FR2.11, FR4.1, FR4.8, FR4.9, AC4.5, AC4.6, AC4.8

### US-006 — Mengelola resep dan pergerakan stok

**Sebagai** owner atau staf, **saya ingin** mencatat resep dan pergerakan stok, **sehingga** pemakaian bahan dapat dihitung secara akurat.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Setiap menu memiliki resep berupa bahan, jumlah, dan satuan; produk as-is tetap memiliki minimal satu bahan.
  - Restock, waste, adjustment, penjualan, dan pembatalan dicatat sebagai stock movement.
  - Stok tidak dapat diedit langsung.
  - Movement tidak dapat diubah atau dihapus dan menyimpan tipe, jumlah, outlet, aktor, dan waktu.
  - Bahan setengah jadi (mis. whipped cream, milk base, saus bechamel) punya resep per batch dari bahan baku saja dan hasil per batch; owner atau staf mencatat produksi per batch, yang memotong bahan baku dan menambah stok bahan setengah jadi dalam satu transaksi.
  - Resep menu bisa memakai bahan baku dan bahan setengah jadi; order memotong stok bahan setengah jadi, bukan bahan bakunya.
- **Traceability:** FR4.1, FR4.2, FR4.5, FR4.12, FR4.13, FR4.14, AC4.1, AC4.2, AC4.4, AC4.11, AC4.12

### US-007 — Menangani stok rendah dan sold out

**Sebagai** owner atau staf, **saya ingin** melihat stok dan peringatan stok rendah, **sehingga** saya dapat mengambil tindakan sebelum bahan habis.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Sistem menampilkan stok bahan per outlet dan threshold yang dapat dikonfigurasi.
  - Item menu menjadi sold out jika salah satu bahan tidak cukup untuk satu porsi.
  - Add-on yang bahan-bahannya tidak cukup menjadi unavailable.
  - Status sold out hanya berlaku pada outlet terkait dan kembali tersedia setelah restock.
- **Traceability:** FR4.3, FR4.7, AC4.3, AC4.7

### US-069 — Mengetahui harga pokok setiap bahan

**Sebagai** owner, **saya ingin** setiap bahan punya harga pokok per outlet yang ikut berubah saat bahan dibeli atau diproduksi, **sehingga** nilai stok, HPP, dan laba bisa dihitung.

- **Fase/Prioritas:** MVP / P1
- **Acceptance criteria:**
  - Harga pokok = rata-rata bergerak per bahan per outlet. PO yang diterima memakai harga satuan baris PO; restock manual wajib diisi harga beli > Rp 0 (owner dan staf); produksi bahan setengah jadi memakai total harga bahan baku terpakai ÷ hasil.
  - Penjualan, waste, adjustment turun, dan bahan baku terpakai produksi dinilai dengan harga pokok saat itu; order yang batal mengembalikan stok dengan harga saat terjual. Setiap movement menyimpan harganya sehingga angka bulan lalu tidak berubah.
  - Bahan yang punya stok tapi belum punya harga ditandai "Belum ada harga" dan tidak dihitung di total.
  - Owner bisa mengatur harga bahan kapan saja di tab Harga bahan (harga awal atau saat harga berubah); setiap perubahan dicatat, movement yang sudah lewat tidak berubah. Harga boleh pakai desimal (maks. 2), opsional.
  - Staf tidak melihat harga pokok, hanya mengisi harga beli saat restock.
- **Traceability:** FR4.15–FR4.18, AC4.13–AC4.17 · wireframe O6c, S7, M5c

### US-072 — Mengetahui nilai stok, stok opname, dan tutup buku bulanan

**Sebagai** owner, **saya ingin** tahu berapa uang yang tertahan di stok, mencocokkan stok dengan hitungan fisik, dan mengunci angka tiap akhir bulan, **sehingga** laba dan nilai stok bisa dipercaya.

- **Fase/Prioritas:** MVP / P1
- **Acceptance criteria:**
  - Tab **Nilai Stok** di Laporan Keuangan (owner) menampilkan nilai stok hari ini, nilai stok akhir bulan (tercatat otomatis pukul 23.59 waktu outlet di hari terakhir bulan, tidak berubah lagi), nilai per outlet, bahan bernilai terbesar, dan bahan berstok yang belum ada harga.
  - Mutasi nilai stok per bulan: stok awal + pembelian + hasil produksi − bahan baku terpakai produksi − HPP − waste ± selisih stok ± perubahan harga oleh owner = stok akhir.
  - Owner dan staf bisa mencatat **stok opname** kapan saja dari layar Stok (desktop dan mobile): jumlah fisik per bahan dibandingkan dengan stok sistem; baris kosong dilewati; selisih langsung jadi adjustment "opname" dalam satu catatan opname; bahan setengah jadi tidak bisa dihitung lebih dari sistem (catat produksi dulu). Staf hanya melihat jumlah, owner juga melihat rupiahnya.
  - Opname dari staf **dicek owner** (Sesuai / Perlu ditindaklanjuti + catatan) tanpa menahan apa pun: stok sudah berubah saat disimpan, tutup buku tetap bisa. Status cek tampil ke staf di riwayat opname.
  - **Tutup buku** per bisnis (semua outlet), hanya untuk bulan yang sudah lewat dan berurutan, tidak bisa dibuka lagi. Ceklis (opname tiap outlet di sekitar akhir bulan, bahan tanpa harga) hanya saran. Setelah ditutup: laba rugi dan nilai stok bulan itu Final; pengeluaran dan pembayaran PO bertanggal bulan itu ditolak; reversal entri bulan itu dicatat di tanggal hari ini.
  - Staf tidak bisa membuka Nilai Stok atau menutup buku, termasuk lewat API.
- **Traceability:** FR4.19, FR4.20, FR3.17, FR3.18, AC4.18–AC4.20, AC3.20, AC3.21 · wireframe O19, S7, S7c, M5, M5d

### US-073 — Melihat waste dan selisih opname dalam rupiah

**Sebagai** owner, **saya ingin** melihat berapa rupiah yang hilang karena waste dan selisih stok, per bahan, outlet, dan staf, **sehingga** saya tahu di mana kebocoran terjadi.

- **Fase/Prioritas:** MVP / P1
- **Acceptance criteria:**
  - Waste dan adjustment (termasuk opname) dinilai dengan harga pokok yang tersimpan di movement-nya.
  - Riwayat movement di layar Stok menampilkan nilai rupiah per movement hanya untuk owner; staf hanya melihat jumlah.
  - Tab Nilai Stok menampilkan waste dan selisih opname per bulan per bahan, per outlet, dan per staf pencatat, beserta totalnya; selisih positif mengurangi total.
- **Traceability:** FR4.21, AC4.20, AC4.21 · wireframe O19, S7, S7c

### US-074 — Mengetahui HPP, margin per menu, dan food cost

**Sebagai** owner, **saya ingin** tahu berapa modal bahan setiap menu dan berapa persen omzet habis untuk bahan, **sehingga** saya bisa menentukan harga dan menu yang menguntungkan.

- **Fase/Prioritas:** MVP / P1
- **Acceptance criteria:**
  - HPP periode = nilai movement penjualan − nilai pengembalian dari order batal, dengan harga pokok yang tersimpan. Food cost = HPP ÷ penjualan menu bersih (tanpa PB1, dikurangi refund).
  - Tab **Margin Menu** per outlet dan periode: harga jual, HPP per porsi (resep × harga pokok saat ini), margin per porsi, food cost %, porsi terjual, dan laba kotor perkiraan; add-on berbayar atau berbahan tampil sebagai baris sendiri; klik baris menampilkan resep dengan harga tiap bahan.
  - Target food cost per bisnis: bawaan 35%, bisa diubah owner kapan saja (atau dikembalikan ke 35%); menu di atas target ditandai. Menu dengan bahan tanpa harga tampil "HPP belum lengkap" dengan nama bahannya.
  - Kartu pendapatan di dashboard owner menampilkan food cost periode.
- **Traceability:** FR4.22, FR4.23, FR3.18, AC4.22, AC4.23, AC3.21 · wireframe O20, O2

### US-008 — Memulai tenant dengan sample menu

**Sebagai** owner baru, **saya ingin** langsung mendapat sample menu yang tampil di web chat, **sehingga** saya dapat mencoba alur produk sebelum memasukkan menu asli.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Tenant baru mendapat item, foto, harga outlet, dan add-on sample di sistem kita.
  - Sample menu langsung tampil saat link outlet dibuka; tidak ada katalog eksternal yang perlu disinkronkan.
  - Owner dapat mengedit atau menghapus semua sample item.
  - Perubahan harga atau ketersediaan langsung terlihat saat menu ditampilkan berikutnya, dan hanya di outlet terkait.
- **Traceability:** FR2.11, FR2.12, AC2.12, AC2.13

## Epic C — Pemesanan melalui web chat

### US-009 — Menampilkan menu utama web chat

**Sebagai** pelanggan, **saya ingin** membuka chat outlet dari browser HP tanpa install aplikasi dan tanpa login, lalu melihat semua pilihan layanan sebagai tombol, **sehingga** saya dapat memilih kebutuhan saya dengan cepat.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Web chat terbuka dari link outlet (`/o/<slug>`) atau QR meja (`/t/<token>`), berbahasa Indonesia, nyaman di layar 360 px tanpa scroll horizontal, dan berbentuk percakapan: pesan outlet, pilihan pelanggan sebagai balasan, tombol, kartu menu, dan kotak teks.
  - Dari link outlet dengan reservasi aktif, menu utama menampilkan tepat: `Pesan`, `Rekomendasi`, `Reservasi`, `Reservasi Saya`; tanpa reservasi hanya `Pesan` dan `Rekomendasi`.
  - Dari QR meja, chat menampilkan outlet dan nomor meja dengan `Pesan` dan `Rekomendasi` saja.
  - Tombol `Pesanan Saya` muncul selama HP ini punya order yang masih aktif.
  - Tombol `Menu utama` selalu terlihat; tombol itu atau mengetik "menu" kembali ke menu utama tanpa membuat apa pun dari alur yang belum selesai, dan keranjang tetap.
- **Traceability:** FR2.0, FR6.1, AC2.1, AC2.14, AC6.1

### US-010 — Menjelajah menu dan membuat keranjang

**Sebagai** pelanggan, **saya ingin** melihat menu outlet di chat dan menambahkan produk ke keranjang, **sehingga** saya dapat membuat pesanan tanpa login ke aplikasi lain.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - `Pesan` menampilkan kartu menu per kategori dengan foto (atau placeholder), deskripsi, dan harga outlet terkait.
  - Item sold out ditandai tidak tersedia dan tidak dapat ditambahkan.
  - Keranjang dapat dibuka, diubah, atau dikosongkan kapan saja.
- **Traceability:** FR2.1, FR2.2, AC2.2

### US-011 — Memilih add-on dan mengonfirmasi pesanan

**Sebagai** pelanggan, **saya ingin** memilih add-on saat menambah item, memberi catatan dapur, dan memeriksa ringkasan, **sehingga** total pesanan saya jelas sebelum dibuat.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Saat item dengan grup add-on ditambahkan, chat menanyakan tiap grup dengan tombol; grup required harus dipilih sebelum item masuk keranjang, grup optional dapat dilewati.
  - Pelanggan dapat menambahkan catatan dapur per item.
  - Ringkasan menampilkan item, kuantitas, add-on, catatan, subtotal, PB1, biaya delivery jika ada, dan total.
  - Order belum dibuat sebelum pelanggan menekan `Pesan & bayar`; harga, PB1, dan biaya delivery dihitung ulang di server.
- **Traceability:** FR2.2, FR2.3, AC2.3–AC2.5

### US-012 — Memilih pickup atau delivery

**Sebagai** pelanggan online, **saya ingin** memilih pickup atau delivery dan mengisi nama serta no HP, **sehingga** pesanan saya diproses sesuai cara pengambilan yang saya inginkan dan staf bisa menghubungi saya.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Order dari link outlet meminta nama dan no HP (tanpa verifikasi/OTP).
  - Delivery juga mewajibkan alamat dan menambahkan biaya flat outlet sebagai baris terpisah.
  - Biaya delivery tidak masuk dasar perhitungan PB1 dan dicatat terpisah di ledger.
  - Pickup tidak meminta alamat dan tidak menambahkan biaya delivery.
- **Traceability:** FR2.6, AC2.7

### US-013 — Memesan dari QR meja

**Sebagai** pelanggan dine-in, **saya ingin** memesan dengan memindai QR di meja, **sehingga** order otomatis terhubung ke outlet dan meja saya tanpa menunggu pelayan.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - QR membuka web chat untuk meja itu (`/t/<token>`); token acak dan unik per meja, bukan nomor meja.
  - Pelanggan mengisi nama untuk dipanggil staf; no HP tidak diminta.
  - Order diberi channel `web_table`, tipe dine-in, meja yang benar, dan bayar dulu (US-062), juga di outlet open bill; order web tidak masuk open bill meja — kecuali owner mengatur "Order QR meja: Masuk open bill" (US-067).
  - Mengirim keranjang yang sama dua kali (double tap, retry) hanya membuat satu order.
  - Outlet tanpa QRIS statis menampilkan menu tanpa tombol tambah dengan catatan "Pesan di kasir" (dari QR meja maupun link outlet); reservasi tetap bisa.
- **Traceability:** FR2.7, FR2.13, AC2.8, AC2.15–AC2.17 · wireframe Q1–Q5 (perlu digambar ulang sebagai web chat) · issue #44

### US-062 — Membayar pesanan web chat dengan QRIS statis

**Sebagai** pelanggan, **saya ingin** langsung membayar pesanan di chat dengan QRIS outlet, **sehingga** pesanan saya segera diproses.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Berlaku untuk kedua kanal web (`web_online`, `web_table`): setelah order dibuat, chat menampilkan nomor order, item, total, QRIS statis outlet, dan batas waktu bayar.
  - "Saya sudah bayar" mengubah payment status menjadi `proof_submitted` tanpa upload bukti dan menghentikan batas waktu; tanpa itu, order batal otomatis di batas waktu.
  - Pelanggan dapat membatalkan order sampai menekan "Saya sudah bayar".
  - Staf mengonfirmasi lunas setelah menemukan transaksi di akun merchant, atau menolak dengan alasan (order batal, stok kembali, alasan tampil di chat).
  - Order dari web tampil di Order Board dengan label kanal, meja atau tipe pickup/delivery, nama pemesan, dan tanda "Pelanggan bilang sudah bayar".
- **Traceability:** FR2.5, FR2.14, FR11.2, FR11.3, FR11.10, AC2.6, AC2.18, AC11.1–AC11.3, AC11.9 · wireframe S2 kartu web

### US-063 — Mengatur link outlet dan QR

**Sebagai** owner, **saya ingin** mengatur link outlet, mengunduh QR outlet dan QR meja, dan mengganti QR yang bocor, **sehingga** pelanggan bisa membuka chat outlet dari poster, kasir, Instagram, Google Maps, atau meja.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Owner menentukan slug link outlet (`/o/<slug>`), unik di seluruh platform; setelah slug diganti, link lama menampilkan bahwa halaman tidak ada dan link baru langsung berlaku.
  - Owner dapat mengunduh QR outlet, QR per meja, dan semua QR meja outlet dalam satu PDF.
  - "Ganti" membuat token baru untuk meja itu; QR lama langsung tidak berlaku dan menampilkan pesan bahwa QR tidak berlaku.
  - Link atau token menentukan outlet dan tenant chat; order dan booking dari link outlet B milik outlet B.
  - Staf tidak dapat mengubah pengaturan ini, termasuk lewat API langsung.
- **Traceability:** FR2.10, FR2.16, AC2.11, AC2.21 · wireframe O8 (perlu diperbarui: pilihan tujuan QR WhatsApp dihapus, slug link outlet ditambah) · issue #44

### US-014 — Membuat order secara konsisten dan aman terhadap stok

**Sebagai** owner, **saya ingin** seluruh kanal memakai fungsi pembuatan order yang sama, **sehingga** stok dan status order konsisten.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Channel yang disimpan adalah `web_online`, `web_table`, atau `counter`; `whatsapp_online` dan `whatsapp_table` dicadangkan untuk Phase 3 dan tidak dibuat oleh alur MVP.
  - Pembuatan order memeriksa dan mengurangi seluruh bahan item dan add-on dalam satu transaksi database.
  - Jika stok tidak cukup saat `Pesan & bayar`, order tidak dibuat dan chat menyebut item yang habis dengan pilihan menghapus atau mengganti.
  - Dua konfirmasi bersamaan untuk porsi terakhir hanya menghasilkan satu order; stok tidak pernah negatif.
  - Sale belum masuk ledger sebelum pembayaran dikonfirmasi.
- **Traceability:** FR2.3, FR2.8, FR2.9, FR4.6, AC2.5, AC2.9, AC2.10

### US-015 — Melihat status pesanan di chat

**Sebagai** pelanggan, **saya ingin** melihat status pesanan saya di chat yang sama, **sehingga** saya mengetahui progres pesanan tanpa menerima pesan di aplikasi lain.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Selama chat terbuka, status (menunggu konfirmasi bayar, disiapkan, siap, dalam pengantaran, ditolak/batal dengan alasan) ter-update sendiri paling lambat 10 detik setelah berubah, tanpa reload.
  - Sistem tidak mengirim pesan apa pun di luar chat (tidak ada WhatsApp, SMS, email, atau push notification).
  - HP yang memesan dapat membuka ulang pesanannya dari `Pesanan Saya` (link outlet atau QR meja yang sama) sampai satu jam setelah order selesai atau batal; chat juga menawarkan link pesanan yang bisa disimpan.
  - Order hanya bisa dibaca dengan access key milik HP pemesan; HP lain yang memindai QR meja yang sama tidak melihat pesanan itu, dan tidak ada bill meja di chat.
  - Pesanan yang sudah dibayar tidak bisa diubah pelanggan; perubahan lewat staf (reversal).
- **Traceability:** FR2.15, FR6.5, FR10.3, AC2.19, AC2.20, AC6.7, AC10.4

## Epic D — Siklus order, pembayaran, dan kasir

### US-016 — Mengelola lifecycle order

**Sebagai** staf, **saya ingin** memindahkan order melalui status yang valid, **sehingga** dapur, bar, pelanggan, dan pembayaran memiliki progres yang selaras.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Order status dan payment status disimpan terpisah.
  - Transisi mengikuti alur sesuai channel dan mode pembayaran outlet.
  - Order unpaid tidak dapat diprepare atau diselesaikan.
  - Setiap transisi tercatat dengan aktor dan waktu.
- **Traceability:** FR10.1, FR10.2, AC10.1–AC10.3

### US-017 — Mengonfirmasi pembayaran QRIS

**Sebagai** staf, **saya ingin** mengecek pembayaran QRIS di akun merchant sebelum menandai lunas, **sehingga** hanya pesanan yang benar-benar dibayar yang diproses dan masuk ledger.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Order web chat yang pelanggannya menekan "Saya sudah bayar" berstatus `proof_submitted` dan tampil dengan tanda "Pelanggan bilang sudah bayar"; tidak ada screenshot.
  - Staf hanya dapat menandai paid setelah mengecek transaksi di akun merchant QRIS.
  - Ledger dibuat saat payment ditandai paid dan menyimpan aktor serta waktu.
  - Jika dana tidak ditemukan, staf menolak dengan alasan wajib; order langsung dibatalkan, bahan dikembalikan dengan reversal movement, tidak ada ledger entry, dan chat pelanggan menampilkan alasan serta ajakan menghubungi outlet.
- **Traceability:** FR10.1, FR11.1–FR11.3, FR11.10, AC11.1–AC11.3, AC11.9

### US-018 — Menerima pembayaran cash dan mengelola shift kasir

**Sebagai** staf kasir, **saya ingin** menerima pembayaran cash dan membuka/menutup shift, **sehingga** kas outlet dapat direkonsiliasi.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Order counter (dine-in dan takeaway) dapat memilih cash atau QRIS; order web chat tidak menawarkan cash.
  - Pembayaran cash meminta nominal diterima dan menampilkan kembalian.
  - Owner mengatur cash drawer per outlet; outlet baru otomatis memiliki satu drawer.
  - Cash hanya dapat diterima jika shift kasir terbuka; satu drawer hanya memiliki satu shift aktif, dan setiap drawer dihitung terpisah di akhir shift.
  - End-of-shift menggunakan blind count, membandingkan cash aktual dengan ekspektasi, mencatat selisih dan penghitung, lalu mem-post shortage/surplus ke ledger.
  - Owner dapat melihat laporan cash count setiap shift beserta selisihnya.
- **Traceability:** FR11.4, FR11.6–FR11.8, AC11.4, AC11.6–AC11.8, AC11.10

### US-019 — Menghitung PB1 dengan benar

**Sebagai** owner, **saya ingin** mengatur PB1 per outlet, **sehingga** pajak dihitung dan dilaporkan terpisah dari pendapatan.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - PB1 dapat diaktifkan dengan rate tertentu atau dimatikan per outlet.
  - PB1 dihitung dari subtotal termasuk add-on, tidak termasuk delivery fee, dan dibulatkan ke rupiah terdekat.
  - Ringkasan/bill menampilkan PB1 sebagai baris tersendiri.
  - Ledger memisahkan PB1 dari revenue.
- **Traceability:** FR11.5, AC11.5

### US-020 — Mengelola open bill dine-in

**Sebagai** staf, **saya ingin** menggabungkan beberapa order dalam satu open bill dan menutupnya saat tamu membayar, **sehingga** layanan dine-in dapat berjalan tanpa pembayaran di awal.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Outlet dapat diatur ke mode `pay first` atau `open bill`; mode ini berlaku untuk order dari counter. Order web chat bayar dulu, kecuali order QR meja makan di sini saat owner memilih "Order QR meja: Masuk open bill" (US-067).
  - Meja/guest hanya boleh memiliki satu open bill.
  - Order counter berikutnya untuk meja atau tamu yang sama bergabung ke bill yang sama; order web chat dari QR meja hanya masuk bill setelah diterima staf bila setting US-067 aktif.
  - Bill menampilkan item, total berjalan, dan durasi terbuka.
  - Bill ditutup dengan satu pembayaran penuh, atau di-split per item (US-064); saat lunas semua order menjadi completed dan sale masuk ledger. PB1 dihitung sekali dari subtotal bill.
  - Jika mode outlet berubah, order baru mengikuti mode baru, sedangkan order yang sudah dibuat mempertahankan flow asalnya.
- **Traceability:** FR10.6–FR10.8, AC10.7–AC10.10

### US-064 — Split bill per item

**Sebagai** staf, **saya ingin** membagi open bill per item sehingga tiap tamu membayar item yang dia pesan, **sehingga** meja dengan banyak tamu tidak perlu menghitung patungan di luar sistem.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Dari open bill (S5, M3) staf memilih "Split per item", lalu memilih item yang belum lunas atau sebagian porsi dari item dengan jumlah lebih dari satu; add-on ikut porsinya.
  - Tiap bagian dibayar cash atau QRIS lewat popup pembayaran yang sama dengan tutup bill; bagian tercatat lunas hanya saat "Pembayaran selesai". Metode boleh berbeda per bagian.
  - QRIS statis: popup menampilkan QRIS outlet dengan item, PB1, dan total bagian itu saja; tamu mengetik nominal bagiannya; staf mengecek mutasi merchant (nominal persis, masuk setelah popup dibuka, belum dipakai bagian lain) sebelum konfirmasi; satu bagian dalam satu waktu. Bagian QRIS tidak menambah uang tunai di shift kasir.
  - Cash: uang diterima dan kembalian dihitung dari total bagian, dan uangnya masuk ke shift kasir yang terbuka.
  - PB1 bagian = PB1 dari semua item yang sudah lunas termasuk bagian ini dikurangi PB1 yang sudah dibayar; tidak pernah negatif dan jumlah semua bagian sama persis dengan total bill.
  - Tiap bagian adalah satu pembayaran dengan entri ledger sendiri (revenue dan PB1, metode bayar, shift kasir untuk cash).
  - Item yang sudah lunas tidak bisa dipilih lagi atau dipindah; dua kasir membayar porsi yang sama bersamaan → hanya satu yang berhasil.
  - Selama bill terbuka, bagian lunas bisa dibatalkan dengan alasan wajib: entri refund, audit log, item kembali belum lunas. Order yang punya item lunas tidak bisa dibatalkan sebelum bagiannya dibatalkan.
  - Order baru tetap bisa masuk bill dan menambah sisa; daftar open bill menampilkan total dan sisa. "Tutup bill & bayar" setelah ada bagian lunas menagih tepat sisanya.
  - Saat item terakhir lunas, semua order completed dan bill tertutup. Tombol mengikuti `allowed_actions` dari server.
  - Web chat pelanggan tidak punya split; bila bill meja ditampilkan (US-067), chat hanya menampilkan sudah dibayar dan sisa.
- **Traceability:** FR10.6, FR10.9, FR11.4–FR11.6, AC10.8, AC10.11–AC10.15 · wireframe S5, S5a, S5b, S5c, M3, M3a, M3b · issue #42

### US-021 — Membatalkan dan membalik order

**Sebagai** owner atau staf berwenang, **saya ingin** membatalkan atau membalik order sesuai statusnya, **sehingga** stok dan keuangan tetap dapat ditelusuri.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Unpaid pay-first order (web chat, dan counter dine-in di outlet pay-first) dibatalkan otomatis setelah batas waktu outlet jika pelanggan belum menekan "Saya sudah bayar"; timer berhenti setelah itu.
  - Pembatalan unpaid mengembalikan bahan dengan reversal movement.
  - Reversal paid order wajib memiliki alasan, membuat refund ledger entry, dan mengembalikan bahan jika belum diprepare.
  - Order yang sudah diprepare mencatat bahan sebagai waste; uang dikembalikan manual di luar sistem.
- **Traceability:** FR10.4–FR10.5, AC10.5–AC10.6

## Epic E — Reservasi dan meja

### US-022 — Mengonfigurasi meja dan aturan reservasi

**Sebagai** owner, **saya ingin** mengatur meja dan aturan reservasi per outlet, **sehingga** ketersediaan meja sesuai kapasitas dan jam operasional.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Owner dapat mengatur nomor/nama meja, kapasitas, area, jam booking, durasi default, booking window, maksimum party size, waktu reminder, dan cancellation cutoff.
  - Semua waktu disimpan dan ditampilkan dalam zona waktu outlet: WIB, WITA, atau WIT.
- **Traceability:** FR9.1, FR9.8, AC9.1, AC9.3, AC9.9

### US-023 — Memesan meja melalui web chat

**Sebagai** pelanggan, **saya ingin** memesan meja dengan memilih jumlah orang, tanggal, dan waktu di web chat outlet, **sehingga** saya tidak perlu menelepon outlet.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - `Reservasi` dari link outlet meminta party size → tanggal → waktu tersedia → nama dan no HP (tanpa verifikasi) → konfirmasi.
  - Sistem hanya menawarkan waktu yang sesuai aturan outlet dan meja yang tersedia.
  - Sistem menetapkan meja terkecil yang cukup untuk party.
  - Party di atas batas maksimum ditolak dengan informasi batas tersebut.
  - Satu no HP maksimal punya 2 booking mendatang per outlet; booking ketiga ditolak dengan ajakan menghubungi outlet dan tidak menahan meja.
  - Konfirmasi booking dua kali (double tap, retry) hanya membuat satu booking.
- **Traceability:** FR9.2, FR6.4, AC9.1–AC9.3, AC9.11, AC6.6

### US-024 — Mencegah double booking

**Sebagai** owner, **saya ingin** sistem mencegah dua reservasi yang waktunya tumpang tindih, **sehingga** pelanggan tidak mendapat meja yang sama.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Pencegahan diterapkan di level database.
  - Request bersamaan atau write yang melewati validasi aplikasi tetap menolak reservasi kedua.
- **Traceability:** FR9.3, AC9.4

### US-025 — Menerima konfirmasi booking dan mengelola reservasi

**Sebagai** pelanggan, **saya ingin** mendapat kode booking dan pengingat di kalender HP, lalu bisa membatalkan atau menjadwal ulang dari chat, **sehingga** saya dapat mengatur rencana kunjungan tanpa menelepon.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Setelah konfirmasi, chat menampilkan outlet, tanggal, waktu, party size, dan **kode booking**, serta link booking yang bisa disimpan.
  - `Tambah ke kalender` mengunduh file kalender berisi booking dengan alert sesuai waktu reminder outlet, dalam zona waktu outlet; sistem tidak mengirim reminder sendiri.
  - Pembatalan/reschedule dilakukan dari `Reservasi Saya` dan diizinkan sampai cancellation cutoff; setelah cutoff, chat menolak dan mengarahkan pelanggan menghubungi outlet.
  - `Reservasi Saya` menampilkan booking mendatang yang dibuat dari HP ini; di HP lain, booking ditemukan dengan kode booking dan no HP yang dipakai saat booking.
  - Kode atau no HP yang salah tidak menampilkan apa pun, dan percobaan salah berulang dibatasi (rate limit).
- **Traceability:** FR9.4–FR9.5, FR6.5, AC9.5, AC9.6, AC9.12

### US-026 — Mengelola reservasi oleh staf

**Sebagai** staf, **saya ingin** melihat dan mengubah reservasi hari ini, **sehingga** saya dapat mengatur meja selama operasional.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Staf dapat melihat reservasi per meja, menambah booking dari telepon/in-person, dan memindahkan meja.
  - Staf dapat menandai seated, completed, cancelled, atau no-show.
  - Setiap perubahan menyimpan aktor dan waktu.
- **Traceability:** FR9.6, AC9.7

### US-027 — Mengelola walk-in dan hold no-show

**Sebagai** staf, **saya ingin** menandai meja walk-in dan membebaskan meja yang no-show setelah 15 menit, **sehingga** inventaris meja selalu mencerminkan kondisi nyata.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Meja yang ditandai occupied oleh walk-in tidak ditawarkan untuk booking overlap.
  - Booking menahan meja selama 15 menit setelah waktu booking.
  - Jika belum seated pada menit ke-15, sistem otomatis menandai no-show dan melepas meja.
  - Jika seated sebelum batas waktu, booking tetap seated.
  - Tidak ada deposit reservasi.
- **Traceability:** FR9.7, FR9.10, AC9.8, AC9.10

### US-068 — Mengosongkan meja setelah tamu pulang

**Sebagai** staf, **saya ingin** melihat meja mana yang terisi dari pesanan atau open bill dan mengosongkannya saat tamu pulang, **sehingga** meja bisa dibooking lagi hari itu tanpa menunggu 12 jam.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Di S6 (hari ini) meja terisi menampilkan "Terisi dari pesanan" atau "Terisi dari open bill", sejak jam berapa, jumlah pesanan, dan tombol "Kosongkan meja"; M4 menampilkan kartu meja terisi di atas daftar booking.
  - Pesanan bayar dulu tetap membuat meja terisi setelah "Selesai" (makanan diantar, tamu masih makan) sampai staf menekan Kosongkan meja; meja open bill kosong sendiri saat bill ditutup atau di-void.
  - Kosongkan meja meminta konfirmasi dengan alasan opsional; pesanan, bill, dan pembayaran tidak berubah; audit log mencatat siapa, kapan, dan alasannya. Pesanan atau bill baru di meja itu membuatnya terisi lagi.
  - Booking hari ini di meja terisi diberi tanda "⚠ meja terisi · pindahkan meja".
- **Traceability:** FR9.11, AC9.14, AC9.18, AC9.20, AC9.21 · wireframe S6b, M4b

## Epic F — Rekomendasi produk

### US-028 — Menampilkan owner's picks dan best sellers

**Sebagai** owner, **saya ingin** menandai produk pilihan dan memberi tag, **sehingga** pelanggan mendapat rekomendasi yang sesuai strategi outlet.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Owner dapat menandai owner's picks dan memberi tag seperti coffee, sweet, atau sharing.
  - Menu Rekomendasi menampilkan owner's picks yang tersedia terlebih dahulu.
  - Berikutnya ditampilkan best sellers berdasarkan unit terjual di outlet tersebut selama 30 hari terakhir.
  - Item sold out dikecualikan, duplikasi dihapus, dan jumlah maksimal 30 item.
- **Traceability:** FR8.1–FR8.2, AC8.1–AC8.2

### US-029 — Menambahkan rekomendasi langsung ke cart

**Sebagai** pelanggan, **saya ingin** menambahkan item dari kartu rekomendasi ke keranjang, **sehingga** saya dapat memesan tanpa mencari ulang di menu.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Rekomendasi tampil sebagai kartu menu outlet di chat, dengan harga dan ketersediaan outlet itu.
  - Item dapat ditambahkan ke keranjang dan melanjutkan alur add-on, ringkasan, dan `Pesan & bayar` normal.
- **Traceability:** FR8.3, AC8.3

### US-052 — Meminta rekomendasi dengan bantuan AI

**Sebagai** pelanggan, **saya ingin** menceritakan selera saya di menu Rekomendasi (misalnya "yang manis buat berdua"), **sehingga** saya mendapat saran menu yang cocok tanpa harus menelusuri seluruh menu.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - AI hanya berjalan di alur Rekomendasi; alur Pesan, Reservasi, dan lainnya tetap berbasis tombol tanpa AI.
  - Saran hanya berisi item aktif yang tersedia di outlet tersebut dengan harga outlet; owner's picks diutamakan bila sesuai permintaan.
  - AI hanya membaca data (menu, tag, ketersediaan, penjualan 30 hari) dan tidak membuat cart, order, atau perubahan stok.
  - Saran tampil sebagai kartu menu; item masuk keranjang hanya saat pelanggan menekannya, lalu mengikuti alur add-on, ringkasan, dan `Pesan & bayar` yang normal (US-029, US-011).
  - Chat langsung menampilkan "Sebentar ya, lagi cariin rekomendasi…" dengan indikator mengetik sebelum AI selesai, sekali per permintaan, supaya chat tidak terasa diam selama proses yang bisa sampai 30 detik.
  - Jika AI gagal atau lebih dari 30 detik, chat menampilkan owner's picks dan best sellers (US-028).
  - Pemanggilan tool AI tercatat dengan aktor `agent`.
- **Traceability:** FR8.4, FR6.3, AC8.4–AC8.7

## Epic G — Ledger, laporan, dan admin web

### US-030 — Menyimpan ledger append-only

**Sebagai** owner, **saya ingin** setiap transaksi keuangan dicatat sebagai ledger append-only, **sehingga** catatan keuangan dapat diaudit dan tidak dapat dihapus diam-diam.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Sale, refund, reversal, expense, delivery fee, PB1, shortage, dan surplus dicatat sebagai entry yang sesuai.
  - Entry tidak dapat diedit atau dihapus oleh UI, API, atau agent.
  - Koreksi hanya dilakukan melalui entry reversal yang merujuk entry asal.
  - Entry mencatat outlet, metode pembayaran jika relevan, aktor, dan waktu.
- **Traceability:** FR3.1, NFR3, AC3.1–AC3.2, ACN3

### US-031 — Mencatat pengeluaran manual

**Sebagai** owner, **saya ingin** mencatat expense cash untuk outlet tertentu, **sehingga** cashflow mencakup pengeluaran operasional.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Layar Pengeluaran hanya untuk pengeluaran langsung; pembelian ke supplier lewat PO ada di tab **PO & Supplier** pada Dashboard (US-057–US-061).
  - Owner dapat memasukkan nominal, deskripsi, tanggal, outlet, kategori, dan sumber uang (US-070).
  - Sistem membuat ledger entry dengan identitas owner.
  - Staff tidak dapat membuka atau menggunakan layar expense.
- **Traceability:** FR3.2, AC3.3

### US-032 — Melihat laporan cashflow

**Sebagai** owner, **saya ingin** melihat cashflow harian, mingguan, dan bulanan per outlet maupun gabungan, **sehingga** saya dapat memantau kesehatan bisnis.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Ringkasan dan tren dihitung dari ledger, bukan dari nilai yang dapat diedit langsung.
  - Cash, QRIS, revenue, delivery fee, dan PB1 ditampilkan terpisah.
  - Batas hari mengikuti zona waktu masing-masing outlet.
  - Staff tidak dapat melihat angka cashflow owner.
  - Laporan menampilkan kas masuk, kas keluar, dan kas bersih beserta perubahan terhadap periode sebelumnya, pengeluaran per outlet, dan daftar pengeluaran terbaru.
- **Traceability:** FR3.3, FR7.2, AC3.4–AC3.5, AC7.1

### US-057 — Membuat purchase order ke supplier

**Sebagai** owner atau staf outlet, **saya ingin** mencatat pesanan barang ke supplier sebagai purchase order (PO) per outlet, **sehingga** pembelian bahan tercatat sejak dipesan, bukan hanya saat dibayar.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Owner dapat mengelola daftar supplier (nama, nomor telepon opsional, catatan) untuk seluruh bisnis.
  - Owner, atau staf untuk outlet yang ditugaskan kepadanya, membuka PO untuk satu outlet dan satu supplier: tanggal order, baris item (bahan dari daftar stok atau item teks bebas, jumlah, satuan, harga satuan dalam rupiah bulat), dan total; PO mendapat nomor per outlet (mis. `PO-A-0012`).
  - Pembuat PO memilih satu termin pembayaran: **bayar mundur (tempo)** dengan tanggal jatuh tempo, atau **bayar di muka** dengan perkiraan tanggal barang datang.
  - Membuat PO tidak membuat ledger entry dan tidak mengubah stok.
  - PO tanpa pembayaran dan tanpa penerimaan barang dapat dibatalkan dengan alasan wajib; PO yang sudah dibayar atau sudah menerima barang tidak dapat dibatalkan.
  - PO yang dibuka staf langsung berstatus terbuka tanpa persetujuan dan mencatat pembuatnya; PO bayar di muka langsung memunculkan permintaan bayar di dashboard owner.
  - Staf tidak dapat membuka PO untuk outlet lain, membatalkan PO, mengelola supplier, atau mencatat pembayaran, termasuk lewat API langsung.
- **Traceability:** FR1.5, FR3.5, FR3.6, FR3.9, AC3.6, AC3.11, AC3.13
- **Catatan alur:** Skema 1 (bayar mundur): PO dibuka → barang datang dan dicek → PO ditutup → pengingat bayar di dashboard owner. Skema 2 (bayar di muka): PO dibuka → notifikasi bayar di dashboard owner → barang tiba dan dicek → PO ditutup.

### US-058 — PO bayar mundur: cek barang, tutup PO, lalu bayar

**Sebagai** owner, **saya ingin** PO tempo baru muncul sebagai pengingat bayar setelah barangnya dicek dan PO ditutup, **sehingga** saya hanya membayar barang yang benar-benar diterima dan tidak melewatkan jatuh tempo.

- **Fase/Prioritas:** MVP / P0
- **Alur:** PO dibuka → barang datang → admin cek qty sesuai PO → PO ditutup → pengingat pembayaran muncul di dashboard owner → owner mencatat pembayaran.
- **Acceptance criteria:**
  - Setelah PO tempo ditutup, kartu **Pembayaran supplier** di dashboard owner menampilkan PO tersebut dengan supplier, outlet, sisa hutang, dan tanggal jatuh tempo.
  - Owner mencatat satu atau beberapa pembayaran (tanggal, nominal, metode cash atau transfer bank) sampai lunas; pembayaran yang melebihi sisa hutang ditolak.
  - Setiap pembayaran membuat satu ledger entry `expense` pada tanggal bayar dengan metode, nomor PO, dan supplier.
  - Pembayaran cash dapat diambil dari laci shift kasir yang sedang terbuka sehingga ekspektasi kas shift itu berkurang; jika tidak, dianggap dibayar di luar laci.
  - Lewat tanggal jatuh tempo (zona waktu outlet) dengan sisa hutang, pengingat ditandai **overdue** dan tampil paling atas; pengingat hilang setelah lunas.
  - Pembayaran tidak dapat diedit atau dihapus.
- **Traceability:** FR3.7, FR3.9, FR3.11, FR11.8, AC3.7, AC3.8, AC3.10

### US-059 — PO bayar di muka: notifikasi bayar, barang tiba, cek, tutup PO

**Sebagai** owner, **saya ingin** diingatkan membayar PO bayar di muka begitu PO dibuka, lalu PO ditutup setelah barang tiba dan dicek, **sehingga** pembayaran di muka tidak terlupa dan barang yang ditunggu tetap terpantau.

- **Fase/Prioritas:** MVP / P0
- **Alur:** PO dibuka → notifikasi pembayaran muncul di dashboard owner → owner membayar → barang tiba → admin cek qty sesuai PO → PO ditutup.
- **Acceptance criteria:**
  - Begitu PO bayar di muka dibuka, kartu **Pembayaran supplier** di dashboard owner menampilkan permintaan bayar untuk PO itu.
  - Owner mencatat pembayaran penuh; ledger `expense` diposting pada tanggal bayar dan permintaan bayar hilang dari dashboard.
  - Setelah dibayar, PO berstatus **menunggu barang**; PO bayar di muka yang belum dibayar tidak dapat ditutup.
  - Laporan menampilkan nilai barang yang sudah dibayar tetapi belum diterima, terpisah dari kas keluar, sampai PO ditutup.
- **Traceability:** FR3.8, FR3.9, FR3.11, AC3.9

### US-060 — Mengecek barang datang terhadap PO dan menutup PO

**Sebagai** owner atau staf outlet, **saya ingin** mengecek apakah qty barang yang datang sesuai PO lalu menutup PO jika sesuai, **sehingga** stok bertambah sesuai barang yang benar-benar diterima dan selisih tidak terlewat.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Saat barang datang, staf (atau owner) melakukan cross-check: mengisi qty yang datang di samping qty PO untuk setiap baris, beserta tanggal terima dan catatan opsional; aplikasi menandai baris yang sesuai dan yang kurang.
  - Baris yang terhubung ke bahan menambah stok lewat movement restock yang merujuk PO, dikonversi ke satuan dasar bahan; baris teks bebas tidak mengubah stok.
  - Barang boleh datang dalam beberapa kali pengiriman; qty yang diterima tidak boleh melebihi qty PO.
  - Jika semua baris sesuai, staf **menutup PO**.
  - Jika ada selisih, staf tidak dapat menutup PO: PO tetap terbuka dengan status **ada selisih** dan kekurangan per baris, serta muncul di daftar **PO ada selisih** pada dashboard owner. Setelah sisanya datang dan sesuai, staf dapat menutupnya; jika tidak, **hanya owner** yang dapat menutup PO itu dengan **catatan wajib**. Untuk PO tempo, hutang menjadi qty diterima × harga satuan (diputuskan). Refund supplier untuk PO bayar di muka yang kurang belum termasuk MVP.
  - Setiap pengecekan dan penutupan mencatat siapa dan kapan, dan PO yang ditutup tidak dapat dibuka lagi.
- **Traceability:** FR1.5, FR3.11, FR4.2, FR4.10, FR4.11, AC4.9, AC4.10

### US-061 — Tab PO & Supplier di dashboard dan pengingat pembayaran

**Sebagai** owner, **saya ingin** melihat seluruh PO di tab tersendiri dan semua pembayaran supplier yang perlu dilakukan di dashboard, **sehingga** saya tahu apa yang harus dibayar dan barang apa yang masih ditunggu.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Dashboard owner memiliki tab **PO & Supplier** (di samping tab Ringkasan) dengan filter outlet dan bulan sendiri, daftar supplier, dan tombol Buka PO; layar Pengeluaran hanya untuk pengeluaran langsung. Staf mendapat layar Purchase Order untuk outletnya (daftar PO, buka PO, cross-check barang) tanpa pembayaran dan hutang.
  - Daftar PO di tab itu memiliki filter terbuka (menunggu barang), ada selisih, menunggu pembayaran, overdue, dan ditutup, serta detail PO berisi baris item, riwayat pengecekan barang, dan riwayat pembayaran beserta pencatatnya.
  - Tab itu memiliki kartu **Pembayaran supplier** (semua PO yang perlu dibayar, tidak ikut filter bulan): PO tempo yang sudah ditutup dan belum lunas (overdue dulu, lalu jatuh tempo terdekat) dan PO bayar di muka yang terbuka dan belum dibayar, masing-masing dengan tombol catat pembayaran.
  - Tab itu memiliki daftar **PO ada selisih** (supplier, outlet, baris yang kurang, sejak kapan) dengan tombol **Tutup dengan catatan** yang hanya tersedia untuk owner.
  - Kartu itu dan laporan cashflow menampilkan total hutang supplier (jumlah overdue dan jatuh tempo 7 hari) serta barang yang sudah dibayar tetapi belum diterima, terpisah dari kas keluar.
  - Tab itu memiliki laporan **Ringkasan PO** per outlet dan bulan (menurut tanggal PO dibuka): jumlah dan nilai PO yang dibuka vs ditutup, barang belum datang / sebagian / sudah datang, dan pembayaran belum dibayar / sebagian / lunas, dipisah bayar mundur dan bayar di muka; setiap angka membuka daftar PO yang sesuai.
  - Staf tidak melihat kartu dan laporan ini, termasuk lewat API langsung.
- **Traceability:** FR3.10, FR3.11, FR3.12, FR7.2, AC3.12, AC3.13, AC3.14

### US-070 — Mengelompokkan pengeluaran per kategori

**Sebagai** owner, **saya ingin** setiap pengeluaran langsung punya kategori dan sumber uangnya, **sehingga** saya tahu uang habis untuk apa dan laporan laba rugi bisa disusun.

- **Fase/Prioritas:** MVP / P1
- **Acceptance criteria:**
  - Setiap bisnis punya 9 kategori bawaan (Sewa, Gaji & upah, Listrik & air, Gas, Internet & pulsa, Perlengkapan, Perawatan & servis, Marketing, Lain-lain) dan kategori sistem **Setor PB1** (untuk menyetor PB1 ke kas daerah, bukan biaya).
  - Owner bisa menambah, mengganti nama, dan menonaktifkan kategori (tidak bisa dihapus); nama unik per bisnis; Setor PB1 tidak bisa diubah.
  - Pengeluaran langsung baru wajib memilih kategori aktif dan akun pembayar ("Dibayar dari"): laci dengan shift buka (mengurangi kas seharusnya shift itu), kas tunai outlet di luar laci, atau rekening bank (US-077). Pengeluaran lama tampil "Tanpa kategori"; pembayaran PO tampil "Pembelian stok (PO)".
  - Layar Pengeluaran punya filter kategori dan kartu pengeluaran per kategori; laporan cashflow bisa menampilkan pengeluaran per outlet atau per kategori.
- **Traceability:** FR3.2, FR3.13, FR3.14, AC3.15, AC3.16 · wireframe O9, O9b, O9c

### US-071 — Melihat hutang supplier, uang muka PO, dan posisi usaha

**Sebagai** owner, **saya ingin** melihat hutang supplier dan uang muka PO di laporan cashflow, serta posisi usaha hari ini, **sehingga** saya tahu kewajiban dan aset di luar kas.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Laporan cashflow menampilkan strip **Di luar kas keluar**: hutang supplier (jumlah overdue dan jatuh tempo 7 hari) dan uang muka PO (barang dibayar belum diterima), per hari ini apa pun periodenya, dengan tautan ke tab PO & Supplier. Kas keluar tidak berubah.
  - Kartu **Posisi usaha** di tab Laba Rugi: kas & bank (US-077) + nilai stok + uang muka PO − hutang supplier − PB1 belum disetor = posisi bersih usaha.
  - Staf tidak melihat strip dan kartu ini, termasuk lewat API.
- **Traceability:** FR3.11, FR3.16, AC3.17, AC3.19, AC3.21 · wireframe O9, O18

### US-075 — Melihat laporan laba rugi

**Sebagai** owner, **saya ingin** laporan laba rugi terpisah dari cashflow, **sehingga** saya tahu usaha saya untung atau rugi, bukan hanya uang masuk dan keluar.

- **Fase/Prioritas:** MVP / P1
- **Acceptance criteria:**
  - Tab **Laba Rugi** di Laporan Keuangan per outlet atau semua outlet, per bulan atau rentang (maks. 1 tahun), dengan perbandingan periode sebelumnya.
  - Pendapatan (penjualan menu tanpa PB1 − refund menu + ongkir) − HPP = laba kotor; − biaya operasional per kategori (tanpa Setor PB1) − pembelian lain lewat PO (baris PO tanpa bahan, saat diterima) − waste dan selisih stok ± selisih kas = laba bersih, masing-masing dengan margin.
  - Pembayaran PO untuk bahan bukan biaya (bahan masuk lewat HPP saat terpakai); PB1 bukan pendapatan. Laporan cashflow tetap berbasis kas dan tidak berubah.
  - Periode bertanda **Sementara** sampai semua bulannya ditutup buku, lalu **Final**.
  - Staf tidak bisa membuka laporan ini, termasuk lewat API.
- **Traceability:** FR3.15, FR3.17, FR3.18, AC3.18, AC3.20, AC3.21 · wireframe O18

### US-077 — Mencatat saldo kas dan rekening

**Sebagai** owner, **saya ingin** tahu saldo uang di kasir/brankas tiap outlet dan di rekening bank, **sehingga** saya tahu uang yang benar-benar ada, bukan hanya arus masuk-keluar.

- **Fase/Prioritas:** MVP / P1
- **Acceptance criteria:**
  - Tiap outlet punya akun Kas tunai (laci kasir + brankas; uang awal laci diambil dari sini); owner menambah rekening bank dan memilih outlet yang QRIS-nya masuk ke rekening itu.
  - Owner mengisi saldo awal per akun dan tanggalnya; saldo awal hanya bisa diubah sebelum ada transaksi atau sebelum bulan ditutup.
  - Saldo bergerak otomatis: tunai → kas outlet, QRIS → rekening QRIS outlet, refund/pengeluaran/bayar PO → akun "Dibayar dari", selisih hitung kas → kas outlet.
  - **Pindah saldo** (mis. setor tunai ke bank) tidak mengubah kas bersih atau laba; **Sesuaikan saldo** ke saldo sebenarnya dengan alasan wajib, selisihnya tampil di laba rugi.
  - Laporan cashflow menampilkan per akun: saldo awal periode, masuk, keluar, pindah, saldo akhir; Posisi usaha memakai saldo hari ini.
  - Staf tidak melihat saldo, termasuk lewat API.
- **Traceability:** FR3.20, FR3.14, FR3.16, AC3.23, AC3.16, AC3.19, AC3.21 · wireframe O9, O9d, O18

### US-076 — Mengunduh laporan keuangan

**Sebagai** owner, **saya ingin** mengunduh laporan bulanan, **sehingga** bisa saya kirim ke akuntan, bank, atau untuk pajak.

- **Fase/Prioritas:** MVP / P1
- **Acceptance criteria:**
  - Tombol **Unduh** di semua laporan keuangan (Cashflow, Pengeluaran, Cash Count, Laba Rugi, Nilai Stok, Margin Menu) dengan pilihan **Excel (.xlsx)** atau **PDF**, mengikuti filter outlet dan periode di layar.
  - Excel: judul kolom Bahasa Indonesia, rupiah sebagai angka, tanggal zona outlet; angkanya sama dengan layar.
  - PDF A4: nama usaha, outlet, periode, status Sementara/Final, waktu unduh dan pengunduh.
  - Laporan bulan yang belum ditutup bertanda Sementara di file.
  - Staf tidak bisa mengunduh, termasuk lewat URL langsung.
- **Traceability:** FR3.19, AC3.22 · wireframe O9, O9b, O10, O18, O19, O20

### US-033 — Menggunakan dashboard admin sesuai peran

**Sebagai** owner atau staf, **saya ingin** menggunakan web app yang menampilkan fungsi sesuai peran dan outlet, **sehingga** pekerjaan saya cepat dan data tetap terbatas.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Owner melihat sales, cashflow, dan stok per outlet serta gabungan.
  - Staff melihat order, open bill, reservasi, dan stok hanya untuk outlet yang ditugaskan.
  - Menu, resep, harga, expense, laporan, outlet, dan akun staf hanya tersedia bagi owner sesuai matriks akses.
- **Traceability:** FR1.4–FR1.5, FR7.1–FR7.2, AC1.5–AC1.6, AC7.1

### US-034 — Memasukkan order dari counter

**Sebagai** staf, **saya ingin** membuat order dine-in dan takeaway dari counter screen, **sehingga** pelanggan yang datang langsung tetap menggunakan proses order dan stok yang sama.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Staf dapat memilih item, kuantitas, add-on, meja bila dine-in, dan metode pembayaran yang tersedia.
  - Order diberi channel `counter`.
  - Order menggunakan fungsi yang sama dengan web chat, termasuk validasi stok dan lifecycle.
- **Traceability:** FR7.4, FR2.8, AC7.3, AC2.9

### US-035 — Menggunakan admin app di desktop dan mobile

**Sebagai** staf, **saya ingin** menyelesaikan pekerjaan operasional dari browser mobile maupun desktop, **sehingga** saya tetap dapat bekerja saat berada di area outlet.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Counter, order board, open bills, stok, dan reservasi dapat digunakan pada viewport 360 px.
  - Tidak ada tindakan utama yang memerlukan horizontal scrolling.
  - MVP membutuhkan koneksi internet dan tidak menyediakan offline mode.
- **Traceability:** FR7.3, NFR7, AC7.2, ACN9

## Epic H — Web chat, keamanan, dan ketahanan sistem

### US-036 — Menyimpan sesi web chat di server lewat API publik

**Sebagai** pelanggan, **saya ingin** chat melanjutkan dari langkah terakhir saat halaman di-refresh atau link dibuka ulang di HP yang sama, **sehingga** keranjang dan isian saya tidak hilang.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Langkah, keranjang, add-on terpilih, dan isian disimpan di server dalam sesi chat yang terikat ke HP; refresh atau buka ulang dalam 2 jam melanjutkan di langkah yang sama.
  - Keranjang tanpa aktivitas selama 2 jam dikosongkan; order dan booking yang sudah dibuat tidak terpengaruh.
  - Web chat memakai endpoint publik `/api/v1/public/*` yang dibatasi oleh slug outlet atau token meja: hanya membaca menu, QRIS statis, dan ketersediaan reservasi outlet itu, membuat order pay-first dan booking untuk outlet itu, dan membaca order/booking dengan access key (atau booking dengan kode booking + no HP).
  - Rate limit per sesi HP dan per IP; request di atas batas ditolak dengan "coba lagi sebentar" tanpa membuat apa pun.
  - 95% request web chat (selain panggilan rekomendasi AI) dijawab dalam 1 detik pada beban normal; state chat tidak disimpan di memori satu instance API.
- **Traceability:** FR6.1, FR6.2, NFR4–NFR6, AC6.5, ACN4–ACN6, ACN8

### US-037 — Menjamin aksi pelanggan diproses maksimal sekali

**Sebagai** owner, **saya ingin** setiap aksi pelanggan diproses maksimal sekali, **sehingga** satu tap tidak menggandakan order, booking, pengurangan stok, atau ledger.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Setiap aksi yang membuat atau mengubah sesuatu (`Pesan & bayar`, "Saya sudah bayar", batal, booking, batal/reschedule booking) membawa idempotency key dari halaman.
  - Key yang sudah diproses mengembalikan hasil sebelumnya, bukan menjalankan ulang.
  - `Pesan & bayar` yang terkirim dua kali, atau job timer yang dikirim ulang RabbitMQ setelah worker crash, menghasilkan tepat satu order, satu stock deduction, dan satu set ledger entry.
- **Traceability:** FR6.4, NFR8, AC6.6, ACN7

### US-038 — Mengisolasi tenant, outlet, dan API

**Sebagai** owner, **saya ingin** data bisnis dan outlet terisolasi di level database serta endpoint terlindungi token, **sehingga** data tidak bocor antar tenant atau antar staf.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - PostgreSQL RLS mencegah tenant 1 membaca baris tenant 2, termasuk query tanpa tenant filter.
  - Akses staf ke outlet ditegakkan oleh database, bukan hanya filter frontend/backend.
  - Endpoint FastAPI selain endpoint publik web chat (`/api/v1/public/*`) dan health check menolak token hilang, invalid, atau expired; request publik dengan slug/token tidak dikenal atau sudah diganti, atau tanpa access key, ditolak tanpa data.
  - Record operasional membawa tenant_id dan outlet_id.
  - Service API dan worker bersifat stateless, containerized, memakai pooled PostgreSQL connections, dan dapat diskalakan tanpa redesign schema/arsitektur.
  - Login dan token dikelola Supabase Auth; token membawa klaim `tenant_id` dan `app_role`; RLS membaca tenant dan pengguna dari sesi database yang diisi backend setelah token diverifikasi, akses outlet dan status aktif dicek langsung ke database, dan backend tidak memakai service role untuk membaca atau menulis data tenant.
  - Token ditandatangani dengan kunci asimetris dan diverifikasi lewat public key; token dengan kunci atau algoritma yang salah ditolak.
- **Traceability:** NFR2, NFR5, NFR6, ACN2, ACN6, ACN8

### US-039 — Memenuhi data residency dan auditability

**Sebagai** owner dan pelanggan, **saya ingin** data disimpan di Indonesia dan perubahan penting dapat diaudit, **sehingga** platform memenuhi kebutuhan kepatuhan dan kepercayaan.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Auth, database, backup, dan object storage berada di Supabase. Supabase tidak punya region Indonesia, sehingga region terdekat (Singapura) dipakai.
  - Data nyata hanya boleh disimpan setelah dasar transfer lintas negara yang ditinjau legal dicatat (T-108) dan privacy notice menyebutkan lokasi penyimpanan; sebelum itu semua environment hanya berisi data dummy.
  - Ledger dan stock movement bersifat append-only.
  - Setiap write pada ledger/stock mencatat actor dan timestamp.
  - Agent tidak memiliki akses tulis langsung ke tabel ledger atau stock.
- **Traceability:** NFR1, NFR3, ACN1, ACN3

## Epic I — Data pelanggan dan privasi PDP

### US-040 — Melihat pemberitahuan privasi sebelum mengisi data

**Sebagai** pelanggan, **saya ingin** tahu data apa yang diminta, untuk apa, disimpan di mana, dan kapan dihapus sebelum saya mengisinya, **sehingga** saya dapat memesan secara transparan.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Sebelum nama, no HP, atau alamat dikirim, chat menampilkan pemberitahuan privasi singkat dan link pemberitahuan lengkap.
  - Data yang dikirim mencatat versi pemberitahuan yang ditampilkan dan waktunya.
  - Tidak ada akun pelanggan dan tidak ada membership di MVP.
- **Traceability:** FR12.1, FR12.3, AC12.1

### US-041 — Menganonimkan data pelanggan setelah selesai

**Sebagai** pelanggan, **saya ingin** data pribadi saya hanya disimpan selama pesanan atau booking berjalan, **sehingga** data saya tidak menumpuk di server.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Nama, no HP, dan alamat dianonimkan otomatis saat order selesai atau batal, atau booking selesai, batal, atau no-show.
  - Order, total ledger, dan riwayat keuangan tetap utuh dengan customer anonim.
  - Data personal hanya disimpan pada customer tables, bukan ledger atau stock movement.
  - HP boleh mengingat nama, no HP, dan alamat terakhir milik pelanggan di perangkat saja untuk mengisi otomatis; pelanggan bisa menghapusnya dari chat; server tidak pernah menghubungkan order dari kunjungan berbeda menjadi profil.
- **Traceability:** FR12.2–FR12.4, AC12.2–AC12.4

## Epic J — Agent layer (US-042, US-043, US-066 MVP; lainnya Phase 2)

### US-042 — Memesan dengan bahasa sendiri lewat AI

**Sebagai** pelanggan, **saya ingin** mengetik pesanan dengan bahasa sendiri di web chat (misalnya "2 es kopi susu oat, satu less sugar, roti bakar 1, ambil sendiri"), **sehingga** saya tidak perlu menelusuri menu dan tombol satu per satu.

- **Fase/Prioritas:** MVP / P0 (PRD v0.21)
- **Acceptance criteria:**
  - Teks bebas di Pesan/menu utama dijawab agent AI dengan tool baca menu (item, add-on, harga outlet), stok, dan quote server; pelanggan cukup menjawab dengan kata biasa ("keju") dan agent mencocokkannya ke opsi add-on di menu.
  - AI bertanya bila ada yang kurang atau ambigu (grup add-on wajib, item yang tidak cocok) dengan tombol jawaban.
  - Item yang tidak ada di menu atau habis disebutkan dan tidak ditambahkan.
  - Ringkasan menampilkan item, add-on, catatan, pickup/delivery, subtotal, PB1, ongkir, dan total; semua angka dari quote server, bukan dari AI.
  - Pelanggan bisa mengubah ringkasan dengan tombol (Ubah) sebelum memesan.
  - Order baru dibuat saat pelanggan menekan `Pesan & bayar`, lewat fungsi order yang sama dengan staf dan web chat (aktor `agent`), lalu alur bayar QRIS normal (US-062).
  - Sebelum `Pesan & bayar` tidak ada order dan tidak ada pengurangan stok; AI tidak punya tool untuk mengubah stok.
  - Chat langsung menampilkan acknowledgement dan indikator mengetik; AI gagal atau lebih dari 30 detik → chat lanjut ke alur tombol (kartu menu) tanpa membuat apa pun.
- **Traceability:** FR2.4, FR2.9, FR6.3, FR6.6, AC2.22, AC2.23, AC6.2, AC6.4 · wireframe C14

### US-043 — Reservasi dengan bahasa sendiri lewat AI

**Sebagai** pelanggan, **saya ingin** meminta reservasi dengan kalimat biasa (misalnya "meja buat 4 besok jam 7 malam"), **sehingga** saya tidak perlu memilih tanggal dan jam satu per satu.

- **Fase/Prioritas:** MVP / P0 (PRD v0.21)
- **Acceptance criteria:**
  - Agent membaca ketersediaan meja (tool baca) dalam zona waktu outlet dan menawarkan jam terdekat yang tersedia bila jam yang diminta penuh.
  - Agent menanyakan yang kurang, lalu masuk ke langkah nama + no HP + privasi dan "Cek lagi" yang sama dengan US-023.
  - Booking dibuat hanya saat pelanggan menekan `Konfirmasi booking`, lewat fungsi booking yang sama; batas party dan batas 2 booking tetap berlaku.
  - AI gagal atau lebih dari 30 detik → chat lanjut ke alur tombol reservasi.
- **Traceability:** FR9.9, FR6.3, FR6.6, AC9.13, AC6.4 · wireframe C15

### US-067 — Pesanan QR meja masuk open bill (staf terima dulu)

**Sebagai** owner outlet open bill, **saya ingin** pesanan dari QR meja masuk ke bill meja setelah diterima staf, dan pelanggan bisa melihat bill mejanya, **sehingga** tamu dine-in bisa pesan berkali-kali dari HP lalu bayar sekali di kasir.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Di O3, pilihan "Order QR meja" (Bayar dulu via QRIS / Masuk open bill · staf terima dulu) hanya muncul dan berlaku saat mode pembayaran dine-in = open bill; default bayar dulu; perubahan berlaku untuk order baru; owner saja.
  - Dengan setting aktif, pelanggan makan di sini menekan "Kirim pesanan" (tanpa langkah QRIS); order berstatus `pending_acceptance`, stok dipotong, belum masuk bill dan belum ke dapur; double tap = satu order.
  - Staf melihat order di kolom "Perlu diterima" (S2, M1). Terima → masuk open bill meja (bill dibuka bila belum ada; satu meja satu bill), status `confirmed`, lalu alur open bill biasa. Tolak → alasan wajib, order batal, stok kembali, alasan tampil di chat.
  - Pelanggan bisa membatalkan sampai order diterima. Tidak diterima dalam batas waktu outlet → batal otomatis.
  - HP yang punya pesanan QR yang sudah diterima di bill itu dapat melihat bill meja selama bill buka: semua item (dari kasir dan QR), subtotal, PB1, total, sudah dibayar, sisa; tanpa nama pemesan dan tanpa tombol bayar. HP lain yang memindai QR tidak bisa melihat bill.
  - Bawa pulang dari QR meja dan semua order link outlet tetap bayar dulu. Outlet tanpa QRIS tetap bisa menerima pesanan makan di sini dari QR.
  - Tombol staf mengikuti `allowed_actions` dari server; semua aksi tercatat (aktor, waktu).
- **Traceability:** FR10.8, FR10.10, FR2.13–FR2.15, AC10.16–AC10.21 · wireframe C8b, C7b, C7c, S2b, O3

### US-066 — Membatasi lingkup agent AI

**Sebagai** owner, **saya ingin** agent AI di web chat hanya mengurus pesanan, rekomendasi, dan reservasi outlet saya dengan akses baca saja, **sehingga** AI tidak membocorkan data, tidak keluar topik, dan tidak membuat apa pun tanpa pelanggan.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Tool hanya baca dan hanya untuk outlet sesi chat: menu (item, add-on, harga, tag), stok/sold out, ketersediaan meja, terlaris, dan quote. Tidak ada tool tulis dan tidak ada akses ke data pelanggan, order, booking, staf, atau keuangan.
  - Maksimal 4 tool call dan 30 detik per pesan; lewat dari itu chat kembali ke tombol.
  - Pertanyaan di luar topik, outlet lain, data orang lain, atau upaya mengubah instruksi → ditolak singkat lalu tampil tombol menu utama.
  - Setiap tool call dicatat (sesi, tool, ukuran hasil) tanpa data pribadi.
- **Traceability:** FR6.3, FR6.6, AC6.8, AC6.9

### US-044 — Menjawab FAQ dan upsell

**Sebagai** pelanggan, **saya ingin** bertanya secara bebas tentang menu, jam buka, dan info outlet lainnya, **sehingga** saya mendapat bantuan yang relevan dalam percakapan.

- **Fase/Prioritas:** P2 / P1
- **Acceptance criteria:**
  - Agent menggunakan data menu, stok, tag, dan penjualan outlet yang benar.
  - Rekomendasi percakapan sudah tersedia di MVP (US-052); story ini memperluas agent ke FAQ dan upsell di luar alur Rekomendasi.
  - FAQ dapat dijawab tanpa mengubah data operasional.
  - Upsell tidak mengubah cart/order secara langsung.
- **Traceability:** FR6.3

### US-045 — Mendapatkan rekomendasi restock dan anomali cashflow

**Sebagai** owner, **saya ingin** menerima saran restock, timing, dan pola cashflow yang tidak biasa, **sehingga** saya dapat mengambil keputusan lebih cepat.

- **Fase/Prioritas:** P2 / P1
- **Acceptance criteria:**
  - Saran menggunakan histori sales velocity dan data cashflow.
  - Saran hanya advisory dan menampilkan dasar/reasoning yang dapat ditinjau owner.
  - Agent tidak memiliki tool untuk mengubah stok, membuat stock movement, atau membuat purchase order.
  - Restock hanya terjadi setelah owner mencatatnya melalui alur deterministik.
- **Traceability:** FR3.4, FR4.4, AC6.3–AC6.4

## Epic K — Scale dan ekspansi (Phase 3)

### US-046 — Mengelola jadwal shift dan saran jadwal staf

**Sebagai** owner, **saya ingin** mencatat shift terjadwal staf (kehadiran sudah dicatat di US-053) dan menerima saran jadwal, **sehingga** kebutuhan manpower dapat direncanakan.

- **Fase/Prioritas:** P3 / P1
- **Acceptance criteria:**
  - Sistem mencatat shift terjadwal dan membandingkannya dengan kehadiran dari US-053.
  - Agent menyarankan jadwal berdasarkan pola demand historis.
  - Jadwal tetap memerlukan keputusan owner dan tidak mengubah penugasan tanpa persetujuan.
- **Traceability:** FR5.2, FR5.5

### US-047 — Mengonfirmasi pembayaran secara otomatis

**Sebagai** owner, **saya ingin** menggunakan payment gateway dynamic QRIS, **sehingga** pembayaran dapat dikonfirmasi tanpa pemeriksaan manual di akun merchant.

- **Fase/Prioritas:** P3 / P1
- **Acceptance criteria:**
  - Gateway menghasilkan QRIS dinamis dengan nominal order.
  - Payment confirmation diterima otomatis dan hanya satu kali untuk setiap transaksi.
  - Setelah confirmed, alur ledger dan order lifecycle yang sudah ada tetap digunakan.
- **Traceability:** FR11.9

### US-048 — Mendukung dropshipper dan marketplace

**Sebagai** dropshipper, **saya ingin** menghubungkan order dengan marketplace, **sehingga** penjualan dan stok dapat dikelola dari satu platform.

- **Fase/Prioritas:** P3 / P2
- **Acceptance criteria:**
  - Tenant dapat menggunakan tipe bisnis dropshipper.
  - Sistem menyediakan integrasi yang direncanakan untuk Shopee, Tokopedia, dan TikTok Shop.
  - Order marketplace memakai prinsip auditability, tenant isolation, dan duplicate-safe processing yang sama.
- **Traceability:** FR1.1, Scope item 15, §10 Phase 3

### US-065 — WhatsApp sebagai kanal pelanggan opsional

**Sebagai** owner, **saya ingin** opsi menghubungkan nomor WhatsApp outlet untuk notifikasi, pengingat, dan mungkin pemesanan, **sehingga** pelanggan yang lebih suka WhatsApp tetap terlayani.

- **Fase/Prioritas:** P3 / P2
- **Acceptance criteria:**
  - Memakai WhatsApp Cloud API resmi lewat queue dan worker dengan retry dan dead-letter; channel `whatsapp_online` dan `whatsapp_table` mulai dipakai.
  - Web chat tetap menjadi kanal utama dan berjalan tanpa WhatsApp.
  - Fondasi awal ada di branch PR #54 (ditutup tanpa merge, disimpan sebagai referensi). Sebelum dikerjakan, cek ulang batasan negara Meta untuk nomor Indonesia (error 130497 saat uji coba).
- **Traceability:** §4 Phase 3, §10 Phase 3

## Epic L — Platform, hosting, dan antrean (Supabase, Railway, RabbitMQ)

### US-049 — Menjalankan environment demo dan pilot di Supabase dan Railway

**Sebagai** tim produk, **saya ingin** menjalankan aplikasi di Supabase dan Railway, **sehingga** demo dapat diperlihatkan ke calon merchant dengan biaya rendah dan jalur yang jelas menuju pilot.

- **Fase/Prioritas:** MVP (demo dan pilot) / P0
- **Acceptance criteria:**
  - Auth, PostgreSQL, dan Storage memakai Supabase; API, worker timer, dan RabbitMQ berjalan di Railway; admin app dan web chat dapat di-host terpisah (Cloudflare Pages atau Vercel).
  - Environment demo, staging, dan produksi terpisah (project dan secret).
  - Demo hanya memakai data dummy, berjalan di Supabase Free dan Railway Hobby, dan pemakaian dipantau dengan alert.
  - Project Supabase Free tidak ter-pause saat demo karena ada keep-alive.
  - Dasar transfer lintas negara (karena Supabase dan Railway berada di Singapura) terdokumentasi sebelum data nyata masuk.
  - Sebelum pilot dengan merchant nyata, checklist promosi lulus: Supabase Pro dengan backup, volume untuk RabbitMQ, API dan worker dipisah, dan keputusan region terpenuhi.
- **Traceability:** NFR1, NFR4, NFR6. Keputusan hosting baru, perlu ditambahkan ke PRD.

### US-050 — Antrean job dengan retry bertingkat dan dead-letter

**Sebagai** owner, **saya ingin** job yang gagal diulang otomatis dan tetap terlihat jika terus gagal, **sehingga** pembatalan order, pelepasan meja, dan anonimisasi tidak hilang diam-diam.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - RabbitMQ hanya dipakai untuk job terjadwal (US-051); request web chat ditangani API langsung. Antrean durable dan pesan persisten.
  - Kegagalan sementara (timeout, deadlock database, 5xx) diulang dengan jeda bertingkat 5 detik, 30 detik, lalu 2 menit, dengan batas percobaan per antrean.
  - Kegagalan permanen (payload tidak valid) langsung masuk dead-letter dengan alasan kegagalan.
  - Pesan dead-letter dapat dilihat, diperiksa, dan diputar ulang atau dibuang oleh admin berwenang; tindakan itu tercatat.
  - Ack dikirim setelah transaksi database commit; redelivery tidak menghasilkan order, stock movement, atau ledger ganda (US-037).
  - Alert muncul jika ada pesan di dead-letter atau antrean menumpuk.
- **Traceability:** NFR4, NFR8, ACN7, ACN10

### US-051 — Job terjadwal yang andal

**Sebagai** owner, **saya ingin** pembatalan order unpaid, pelepasan no-show, dan anonimisasi berjalan tepat waktu walau layanan restart, **sehingga** stok, meja, dan data pelanggan tidak tertahan karena timer hilang.

- **Fase/Prioritas:** MVP / P0
- **Acceptance criteria:**
  - Job disimpan di database dan dipublikasikan ke RabbitMQ saat jatuh tempo; restart broker atau worker tidak menghilangkan job.
  - Handler idempotent dan memeriksa status terkini sebelum bertindak (misalnya pelanggan sudah menekan "Saya sudah bayar", atau booking sudah seated).
  - Job yang terlambat karena downtime tetap dijalankan segera setelah sistem pulih.
  - Job yang dibatalkan (misalnya setelah "Saya sudah bayar") tidak dijalankan.
  - Berlaku untuk unpaid timeout (US-021), no-show 15 menit (US-027), dan anonimisasi data pelanggan setelah order/booking selesai (US-041). Tidak ada job reminder reservasi; pengingat lewat file kalender (US-025).
- **Traceability:** FR10.4, FR9.10, FR12.2, NFR4, ACN10

## Epic M — Kehadiran staf (MVP)

### US-053 — Clock in dan clock out staf

**Sebagai** staf, **saya ingin** mencatat jam masuk dan jam pulang di tablet absensi outlet dengan foto selfie, **sehingga** kehadiran saya tercatat tanpa buku absen dan terbukti saya berada di outlet.

- **Fase/Prioritas:** MVP (Phase 1 dan pilot) / P0
- **Acceptance criteria:**
  - Clock in dan clock out hanya bisa dilakukan di tablet absensi outlet (US-055); waktu ditampilkan dalam zona waktu outlet.
  - Di tablet, staf memilih namanya (tanpa PIN) dari daftar staf yang ditugaskan ke outlet itu, lalu mengambil selfie dengan kamera depan; catatan hanya tersimpan bersama foto tersebut.
  - Jika kamera tidak tersedia atau foto dibatalkan, tidak ada yang tercatat dan tablet meminta selfie ulang.
  - Satu staf hanya memiliki satu catatan terbuka; clock in kedua ditolak. Staf yang tidak ditugaskan ke outlet itu tidak muncul di daftar, dan permintaan API langsung untuk outlet lain ditolak.
  - Clock in atau clock out dari HP staf sendiri atau admin app tidak tersedia; di admin app staf hanya melihat riwayatnya sendiri, termasuk selfie-nya.
  - Clock out tanpa catatan terbuka ditolak; setelah clock out, durasi ditampilkan.
  - Sebelum clock in pertama, staf melihat pemberitahuan bahwa selfie disimpan 45 hari dan hanya dilihat owner dan dirinya sendiri.
  - Jika staf belum clock out sampai jam tutup outlet ditambah masa tenggang (default 1 jam, diatur owner per outlet), catatan ditandai "perlu dikoreksi". Sistem tidak mengarang jam pulang, jam kerjanya belum dihitung, dan staf dapat clock in lagi.
  - Staf hanya melihat catatan kehadirannya sendiri.
- **Traceability:** FR5.1, FR5.3, FR5.7, AC5.1–AC5.3, AC5.5, AC5.6, AC5.8

### US-054 — Melihat dan mengoreksi kehadiran staf

**Sebagai** owner, **saya ingin** melihat jam kerja staf per outlet dan mengoreksi catatan yang salah, **sehingga** rekap kehadiran dapat dipercaya.

- **Fase/Prioritas:** MVP (Phase 1 dan pilot) / P0
- **Acceptance criteria:**
  - Owner melihat kehadiran semua staf per outlet, staf, dan rentang tanggal: jam kerja per hari, total, catatan yang ditandai, serta selfie clock in dan clock out untuk memeriksa apakah orangnya sesuai.
  - Batas hari mengikuti zona waktu masing-masing outlet.
  - Koreksi atau pengisian jam pulang yang hilang wajib disertai alasan; nilai asli tetap dapat dilihat, dan owner, waktu, serta alasan dicatat.
  - Staf tidak dapat membuka laporan ini atau mengoreksi catatan, termasuk lewat API langsung.
  - Perhitungan gaji dan lembur tidak termasuk MVP.
- **Traceability:** FR5.4, FR5.7, AC5.4–AC5.5, AC5.8

### US-055 — Memasang tablet absensi di outlet

**Sebagai** owner, **saya ingin** menghubungkan tablet di outlet sebagai perangkat absensi, **sehingga** staf hanya bisa absen saat benar-benar berada di outlet.

- **Fase/Prioritas:** MVP (Phase 1 dan pilot) / P0
- **Acceptance criteria:**
  - Owner membuat kode pairing sekali pakai per outlet di admin app; tablet yang memasukkan kode itu tetap login sebagai outlet tersebut.
  - Sesi tablet hanya bisa menampilkan staf outlet itu dan mencatat clock in/out; order, laporan, pengaturan, dan data outlet lain ditolak.
  - Owner melihat tablet outlet beserta aktivitas terakhirnya dan dapat melupakannya ("Lupakan perangkat", dengan konfirmasi) kapan saja; tablet yang dilupakan langsung ditolak dan harus di-pairing ulang dengan kode baru.
  - Satu outlet hanya boleh punya satu tablet aktif. Selama masih ada tablet aktif, owner tidak bisa membuat kode pairing baru dan pairing tablet lain ditolak; untuk ganti tablet, owner melupakan tablet lama dulu lalu pairing tablet baru.
- **Traceability:** FR5.6, AC5.7

### US-056 — Melihat jam ramai, jam sepi, dan keramaian outlet

**Sebagai** owner, **saya ingin** melihat jam ramai dan jam sepi serta seberapa ramai tiap outlet saat ini, **sehingga** saya dapat mengatur staf, stok, dan promo sesuai kondisi outlet.

- **Fase/Prioritas:** MVP / P1
- **Acceptance criteria:**
  - Dashboard menampilkan order per jam untuk outlet dan periode terpilih, dalam jam buka dan zona waktu outlet.
  - Jam ditandai ramai jika order ≥ 130% rata-rata per jam, dan sepi jika ≤ 60%.
  - Peta keramaian hari × jam memakai rata-rata order per jam selama 4 minggu terakhir.
  - Tiap outlet menampilkan keramaian saat ini: meja terisi dari total meja, jumlah order aktif, dan status Ramai (≥ 75% meja terisi), Sepi (≤ 25%), atau Normal.
  - Filter "Semua jam / Jam ramai / Jam sepi" membatasi revenue, jumlah order, komposisi kanal, dan metode bayar ke order pada jam tersebut; stok dan keramaian saat ini tidak terpengaruh.
  - Staf tidak dapat melihat tampilan ini, termasuk lewat API langsung.
- **Traceability:** FR7.5–FR7.8, AC7.4–AC7.7

## Traceability ringkas

| Area PRD | User story |
|---|---|
| FR1 Business, outlet, staff | US-001–US-004 |
| FR2 Order intake (web chat, link outlet, QR meja) | US-008–US-015, US-034, US-042, US-062, US-063 |
| FR3 Cashflow and owner finance | US-030–US-032, US-045, US-057–US-061, US-070–US-077 |
| FR4 Menu, stock, inventory | US-005–US-008, US-014, US-021, US-045, US-060, US-069, US-072–US-074 |
| FR5 Staff attendance (MVP) and scheduling (Phase 3) | US-046, US-053–US-055 |
| FR6 Web chat | US-009, US-015, US-023, US-025, US-036–US-037, US-042–US-045, US-052, US-066 |
| FR7 Admin web app | US-003, US-033–US-035, US-056 |
| FR8 Recommendations | US-028–US-029, US-052 |
| FR9 Reservations | US-022–US-027, US-043 |
| FR10 Order lifecycle | US-004, US-015–US-021, US-034, US-064 |
| FR11 Payments & tax | US-017–US-020, US-047, US-062, US-064 |
| FR12 Customer data & privacy | US-040–US-041 |
| NFR1 Data residency | US-039 |
| NFR2 Multi-tenancy | US-038 |
| NFR3 Auditability | US-030, US-039 |
| NFR4 Reliability | US-036, US-050–US-051 |
| NFR5 Security | US-036, US-038 |
| NFR6 Scalability | US-036, US-038 |
| NFR7 Connectivity | US-035 |
| NFR8 Duplicate-safe processing | US-014, US-037, US-050 |
| Hosting dan antrean (Supabase, Railway, RabbitMQ) | US-049–US-051 |
| Phase 3 WhatsApp (opsional) | US-065 |

## Definition of Done umum

Sebuah user story selesai apabila:

1. Seluruh acceptance criteria story dan AC PRD yang dirujuk lulus pada test yang relevan.
2. Akses owner/staff, tenant, dan outlet diuji melalui UI serta API bila story menyentuh data sensitif.
3. Perubahan deterministik pada order, stock, payment, reservation, dan ledger memiliki audit trail.
4. Alur web chat yang relevan diuji di layar 360 px dan untuk aksi ganda (double tap, retry setelah koneksi putus) serta rate limit.
5. Tidak ada regresi terhadap alur order dari link outlet (`web_online`), QR meja (`web_table`), dan counter.
