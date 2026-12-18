# ♻️ Jemputin — Platform Ekonomi Sirkular & Bank Sampah Digital

**Jemputin** adalah aplikasi web full-stack (dengan fallback mode offline terisolasi per akun) untuk penjemputan sampah daur ulang multi-kategori, verifikasi timbang ulang oleh kurir dan mitra Bank Sampah, kalkulator emisi karbon (CO₂), edukasi berhadiah poin (*Learn & Earn*), serta sistem pencairan poin yang aman dengan verifikasi PIN 6 digit.

## 🌟 Fitur Utama (Versi 2.0 Full-Stack & PWA)

- **Backend API + Database Relasional SQLite (`server.py`):** Tanpa perlu `pip install` atau `npm install` — berjalan langsung menggunakan Python 3 standar dengan database `data/jemputin.db` dan penyimpanan foto lokal (`uploads/`).
- **Keamanan & Autentikasi Modern:** Hashing kata sandi & PIN dengan `scrypt` + per-user random salt, sesi `HttpOnly` cookie, **Remember Me (30 hari)**, **Lupa Kata Sandi berbasis OTP**, isolasi data ketat per akun, serta proteksi DOM XSS.
- **Ekosistem 3 Role Lengkap:**
  - **Nasabah (`dashboard.html`, `pickup.html`, `locations.html`, `edukasi.html`, `profile.html`):** Jadwal penjemputan multi-item (Plastik, Kardus, Kaca, Logam, Minyak Jelantah, Elektronik) + pin peta GPS + kompresi foto otomatis, pelacakan status 5 tahap, pembatalan/ubah jadwal, rating & ulasan, kalkulator emisi interaktif, grafik periode kalender nyata (7 Hari / 30 Hari / 1 Tahun) + komposisi donut, gamifikasi (level, streak, badge, referral, papan peringkat), dan pencairan poin dengan PIN 6-digit + struk cetak/PDF (Transfer Bank, E-Wallet, Voucher Belanja, Pulsa/PLN, Donasi Pohon).
  - **Kurir (`courier.html`):** Terima tugas penjemputan, navigasi rute Google Maps ke koordinat nasabah, input berat aktual hasil timbang ulang, dan unggah foto serah terima.
  - **Admin Mitra (`admin.html`):** Verifikasi setoran & pencairan poin resmi, persetujuan disbursement dana, pengaturan tarif poin & CO₂ dinamis, manajemen mitra & jam operasional, serta CMS artikel edukasi.
- **Direktori & Peta Mitra Terintegrasi (`locations.html`):** Satu sumber data tersinkronisasi antara daftar dan marker Leaflet, deteksi GPS + sortir jarak terdekat (Haversine), jam buka dinamis, filter kategori sampah, serta tombol pilih langsung dari popup peta.
- **Edukasi & Kuis *Learn & Earn* (`edukasi.html`):** 7 kode jenis plastik lengkap, pencarian & filter kategori, URL routing (`#artikel/<slug>`), penghentian video YouTube otomatis, validasi newsletter, dan kuis singkat berhadiah poin.
- **PWA & Aset Teroptimasi:** Dilengkapi `manifest.json` + `sw.js`, komponen navbar/pencarian global/pusat notifikasi terpadu, dan seluruh ikon pembayaran telah dikompresi ke format WebP (<85 KB total).

## 🚀 Cara Menjalankan Aplikasi

### Mode 1: Full-Stack SQLite + API Server (Direkomendasikan)
Pastikan Python 3 terpasang, lalu jalankan satu perintah di folder proyek:

```bash
python3 server.py
```

Buka browser dan kunjungi: **`http://localhost:8000`**

### Mode 2: Statis / Tanpa Server
Jika membuka `index.html` langsung di browser atau lewat VS Code Live Server, `assets/js/api.js` otomatis beralih ke mode offline terisolasi per akun dengan hashing SHA-256 dan kompresi foto client-side.

## 👤 Akun Demo Siap Pakai

| Role | Username | Kata Sandi | PIN Pencairan | Akses |
| :--- | :--- | :--- | :--- | :--- |
| **Nasabah** | `andi` | `Jemputin123!` | `123456` | Dashboard, Jemput, Lokasi, Edukasi, Profil |
| **Kurir** | `kurir1` | `Kurir123!` | `123456` | Panel Kurir (`courier.html`) |
| **Admin Mitra** | `admin` | `Admin123!` | `123456` | Panel Admin (`admin.html`) & Panel Kurir |

## 📁 Struktur Direktori

```text
jemputin/
├── server.py               # Backend REST API Python 3 + SQLite + Object Storage
├── manifest.json           # Konfigurasi PWA
├── sw.js                   # Service Worker PWA
├── index.html              # Beranda + statistik langsung & daftar tarif
├── login.html              # Masuk + Remember Me + OTP Lupa Kata Sandi
├── register.html           # Daftar akun + validasi WA, email, referral, PIN
├── locations.html          # Direktori & peta Leaflet tersinkronisasi + GPS
├── pickup.html             # Form penjemputan multi-item + pin GPS + kompresi foto
├── dashboard.html          # Analitik, kalkulator emisi, gamifikasi, pencairan PIN
├── edukasi.html            # Artikel (7 kode plastik), filter, routing, & kuis poin
├── profile.html            # Profil, alamat tersimpan, rekening favorit, ubah sandi/PIN
├── courier.html            # Panel operasional kurir & timbang ulang aktual
├── admin.html              # Panel admin mitra (verifikasi, disbursement, tarif, CMS)
├── data/jemputin.db        # Database SQLite otomatis dibuat saat server.py berjalan
├── uploads/                # Penyimpanan file foto bukti timbangan & kurir
└── assets/
    ├── css/main.css        # Design system terpadu
    ├── js/utils.js         # Keamanan XSS, kompresi gambar, Toast & Confirm Modal
    ├── js/api.js           # Klien API terpadu + engine fallback offline
    ├── js/layout.js        # Navbar terpadu, Global Search, Pusat Notifikasi
    ├── icons/              # Ikon PWA (192px & 512px)
    └── *.webp              # Logo bank & e-wallet terkompresi
```
