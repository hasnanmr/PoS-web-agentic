# Rilis Thinker ke Google Play Store

Alur dari daftar akun Google Play Console sampai app `app.thinker.pos` tayang di Play Store.
Langkah teknis (keystore, `bubblewrap build`, `assetlinks.json`) ada di [README.md](README.md).

> Biaya dan aturan Google di bawah ini berlaku per akhir 2026 dan sering berubah. Cek lagi di
> halaman pendaftaran Play Console (play.google.com/console/signup) sebelum membayar.

## Gambaran besar

```mermaid
flowchart TD
    A[Pilih jenis akun] --> B{Sudah punya PT / CV<br/>dengan NIB?}
    B -- Ya --> C[Ajukan nomor D-U-N-S<br/>gratis, 3–14 hari]
    C --> D[Siapkan domain + website<br/>+ email domain perusahaan]
    D --> E[Daftar Play Console<br/>jenis Organization, US$25]
    B -- Belum --> F[Daftar Play Console<br/>jenis Personal, US$25]
    E --> G[Verifikasi identitas, kontak,<br/>dan HP Android]
    F --> G
    G --> H[Buat app Thinker + upload .aab<br/>isi listing, privasi, Data safety]
    H --> I[Set ANDROID_CERT_FINGERPRINTS<br/>di Railway, redeploy admin]
    I --> J{Jenis akun?}
    J -- Personal --> K[Closed test wajib<br/>min. 12 tester × 14 hari]
    K --> L[Apply for production<br/>isi kuesioner hasil tes]
    J -- Organization --> M[Closed test opsional<br/>disarankan dengan restoran pilot]
    L --> N[Review Google]
    M --> N
    N --> O[Rilis production 🎉]
```

## 1. Pilih jenis akun

| | **Personal** | **Organization (perusahaan)** |
|---|---|---|
| Untuk | Perorangan | PT, PT Perorangan, CV dengan NIB |
| Biaya | US$25 sekali bayar | US$25 sekali bayar |
| Dokumen | KTP / paspor | Dokumen perusahaan + **D-U-N-S** |
| Nama developer di Play Store | Nama pribadi | Nama perusahaan |
| Syarat sebelum production | **Closed test min. 12 tester × 14 hari** | Tidak ada |
| Akses tim | Terbatas | Bisa undang anggota tim |

**Saran:** pakai akun **Organization** kalau badan usaha sudah ada. Owner restoran memasukkan data
keuangan ke Thinker, jadi nama perusahaan lebih dipercaya, dan app bisa langsung rilis. Akun
personal tidak bisa diubah menjadi organisasi, tapi app bisa dipindahkan antar akun nanti.

## 2. Persiapan (sebelum bayar)

### Akun Organization
- [ ] Badan usaha punya **NIB** (OSS).
- [ ] **Nomor D-U-N-S** sudah keluar (gratis; ajukan lewat link D-U-N-S lookup di Play Console
      atau dnb.com). Urus ini paling awal.
- [ ] Nama dan alamat perusahaan yang akan diisi di Play Console **persis sama** dengan data
      D-U-N-S (termasuk "PT", titik, koma). Ini penyebab penolakan paling sering.
- [ ] **Website perusahaan** (domain bisa diverifikasi lewat Google Search Console). Domain
      yang sama dipakai untuk custom domain app, lihat langkah 4.
- [ ] Email kontak dengan domain perusahaan + nomor telepon.
- [ ] Dokumen cadangan bila diminta: akta, NIB, NPWP badan.

### Akun Personal
- [ ] KTP / paspor, nama sama persis dengan yang diisi.
- [ ] Nomor HP + email kontak.

### Keduanya
- [ ] Akun Google khusus bisnis (bukan Gmail pribadi).
- [ ] Kartu kredit/debit Visa/Mastercard yang bisa transaksi luar negeri (US$25 ≈ Rp400 ribu).
- [ ] HP Android untuk verifikasi lewat app Play Console.
- [ ] (Legal Indonesia) Pendaftaran **PSE Lingkup Privat** di Komdigi lewat OSS. Tidak dicek
      Google saat daftar, tapi kewajiban perusahaan; konfirmasi dengan konsultan legal.

## 3. Daftar dan verifikasi

1. Buka Play Console, pilih jenis akun, bayar US$25.
2. Isi data developer (nama, alamat, D-U-N-S untuk organisasi).
3. Verifikasi identitas, email, nomor telepon, dan HP Android.
4. Tunggu verifikasi Google (biasanya beberapa hari).

## 4. Siapkan app (teknis, lihat README)

1. **Custom domain dulu** (mis. `app.<domain-perusahaan>`) sebelum `.aab` pertama: mengganti host
   setelah rilis berarti rilis versi app baru. Update host di `twa-manifest.json` dan domain
   service admin di Railway.
2. Buat upload keystore (`keytool`), simpan file + password di password manager.
3. `bubblewrap update --skipVersionUpgrade` lalu `bubblewrap build` → `app-release-bundle.aab`.

## 5. Buat app di Play Console

- [ ] *Create app*: nama **Thinker**, bahasa default Indonesia, App, Free.
- [ ] Upload `.aab` ke track **Closed testing** (atau Internal testing untuk coba sendiri dulu).
- [ ] Aktifkan **Play App Signing** (default).
- [ ] **Store listing**: deskripsi singkat dan lengkap, ikon 512×512
      (`admin/public/icon-512.png`), feature graphic 1024×500, min. 2 screenshot HP (layar M1–M6).
- [ ] **Kebijakan privasi** (URL publik) yang mencakup data owner dan staff, bukan hanya
      pelanggan web chat.
- [ ] **Data safety**: email akun, nama staff, nama/no. HP pelanggan untuk order dan reservasi,
      selfie absensi (di tablet, bukan di app ini); dienkripsi saat dikirim dan disimpan.
- [ ] **Content rating** (kuesioner), target audiens 18+, kategori Business.
- [ ] **App access**: akun demo (email + password) untuk reviewer dan pre-launch report. Tanpa
      ini reviewer hanya melihat layar login dan review bisa ditolak.

## 6. Digital Asset Links (hilangkan address bar)

1. Play Console → *Test and release → App integrity → App signing* → salin **SHA-256 App signing
   key**. Tambahkan juga SHA-256 upload key (untuk APK hasil build lokal).
2. Railway → service admin → variabel
   `ANDROID_CERT_FINGERPRINTS="AA:BB:…","11:22:…"` → redeploy.
3. Cek `https://<domain>/.well-known/assetlinks.json` dan buka app: tidak boleh ada address bar.

## 7. Testing

### Siapa yang mengetes?
**Bukan Google.** Tester adalah orang yang kita rekrut sendiri. Google hanya menghitung bahwa
mereka opt-in dan tetap terdaftar. Satu-satunya tes dari Google adalah **pre-launch report**
(robot membuka app di beberapa HP sungguhan dan melaporkan crash serta screenshot).

### Alur closed test
1. Buat track **Closed testing**, masukkan email Gmail tester atau satu Google Group.
2. Bagikan **link opt-in** → tester tekan "Become a tester" → install Thinker dari Play Store.
3. Tester butuh akun: buat **bisnis demo** dan undang tester sebagai owner atau staff.
4. **Akun Personal:** minimal **12 tester tetap terdaftar 14 hari berturut-turut**. Kalau ada
   yang keluar sehingga jumlahnya kurang dari 12, hitungannya bisa tidak sah. Rekrut 15–20
   orang sebagai cadangan.
5. **Akun Organization:** tidak wajib, tapi disarankan 1–2 minggu dengan restoran pilot.

### Sumber hasil tes
| Sumber | Dari |
|---|---|
| Feedback pribadi tester di Play Store (masuk Play Console) | Tester |
| Crash & ANR (Android vitals) | Otomatis dari HP tester |
| Pre-launch report | Robot Google |
| Grup WhatsApp / form masukan | Kita sendiri (paling berguna) |

Perbaikan dari masukan tester cukup deploy web (TWA menampilkan web app); upload `.aab` baru
hanya bila ikon, host, atau pengaturan Android berubah.

## 8. Rilis production

1. **Personal:** setelah 14 hari, *Apply for production* → kuesioner (cara rekrut tester, masukan
   yang didapat, perubahan yang dibuat). Jawab konkret, sebutkan restoran pilot.
2. **Organization:** langsung buat rilis di track **Production**.
3. Review Google (beberapa hari, bisa lebih untuk app pertama).
4. Mulai dengan **staged rollout** (mis. 20%), pantau Android vitals, lalu naikkan ke 100%.

## 9. Setelah rilis

- Update web → langsung sampai ke pengguna app, tanpa review Play.
- Update Android (ikon, host, versi Bubblewrap, target SDK) → naikkan `appVersionCode` +
  `appVersionName`, `bubblewrap build`, upload `.aab` baru.
- Google mewajibkan target SDK terbaru tiap tahun (biasanya tenggat Agustus): jalankan
  `bubblewrap update` setahun sekali dan rilis ulang.
- Tablet absensi (K0–K4) **tidak** masuk app ini; tetap dibuka di browser tablet outlet.
