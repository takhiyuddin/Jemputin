# ♻️ Jemputin - Bebas Sampah, Mulai dari Rumah ✨

**Jemputin** adalah platform ekonomi sirkular dan pengelolaan sampah berbasis web. Aplikasi ini memudahkan masyarakat untuk mendaur ulang sampah (plastik, kardus, dan elektronik) dengan cara menjadwalkan penjemputan langsung dari rumah. Setiap sampah yang disetorkan akan dikonversi menjadi **Poin** yang dapat dicairkan, sekaligus membantu melacak kontribusi pengguna dalam mengurangi emisi karbon (CO₂).

## 🌟 Fitur Utama

- 🔐 **Autentikasi Pengguna:** Sistem Login dan Registrasi sederhana untuk mengelola akun.
- 📊 **Dashboard Interaktif:** Memantau saldo poin, total sampah yang disetor (Kg), total emisi CO₂ yang berhasil dicegah, dan grafik tren performa setoran.
- 💸 **Pencairan Poin (Tarik Saldo):** Saldo poin dapat dicairkan melalui berbagai metode:
  - E-Wallet (GoPay, OVO, DANA, ShopeePay)
  - Transfer Bank (BCA, BNI, Mandiri, BRI, dll)
  - **Scan QRIS** (Mockup integrasi QR Code dinamis)
- 🚚 **Jadwal Penjemputan:** Form pemesanan kurir jemput sampah lengkap dengan fitur unggah foto bukti timbangan.
- 🗺️ **Direktori & Peta Lokasi:** Pencarian lokasi mitra Bank Sampah terdekat yang terintegrasi dengan peta interaktif (Leaflet.js) beserta status operasional (Buka/Tutup).
- 📚 **Edukasi Lingkungan:** Kumpulan artikel, tips, dan wawasan seputar pengelolaan sampah dan ekonomi sirkular.

## 🛠️ Teknologi yang Digunakan

Aplikasi ini dibangun menggunakan teknologi *Frontend* modern murni tanpa memerlukan *backend* server tambahan untuk tahap purwarupa *(prototype)*:
- **HTML5 & CSS3** (Vanilla CSS dengan implementasi desain UI/UX bergaya *glassmorphism* & *modern bento grid*)
- **JavaScript (Vanilla)**
- **Bootstrap 5.3.0** (Framework CSS)
- **Bootstrap Icons** (Ikonografi)
- **Chart.js** (Visualisasi grafik performa di Dashboard)
- **Leaflet.js & OpenStreetMap** (Peta interaktif direktori Bank Sampah)
- **QR Server API** (Generator QRIS dinamis untuk pencairan saldo)
- **Web LocalStorage API** (Penyimpanan database *client-side* untuk menampung data user, riwayat, dan saldo poin sementara)

## 📁 Struktur Direktori File

```text
📁 jemputin/
├── index.html       # Halaman Beranda (Landing Page)
├── login.html       # Halaman Login Pengguna
├── register.html    # Halaman Pendaftaran Akun
├── dashboard.html   # Halaman Utama Panel Pengguna (Statistik & Pencairan)
├── pickup.html      # Halaman Form Jadwal Penjemputan Sampah
├── locations.html   # Halaman Peta & Daftar Mitra Bank Sampah
└── edukasi.html     # Halaman Artikel & Modul Edukasi Lingkungan
```

## 🚀 Cara Instalasi & Menjalankan Aplikasi

Karena aplikasi ini berjalan sepenuhnya di sisi *Client (Frontend)*, instalasinya sangat mudah:

1. **Clone atau Unduh Repositori**
   ```bash
   git clone https://github.com/username-kamu/jemputin.git
   ```
2. **Buka folder project**
   Navigasikan ke dalam folder project yang sudah diunduh.
3. **Jalankan di Browser**
   - Kamu bisa langsung mengklik ganda file `index.html` untuk membukanya di browser (Chrome/Edge/Firefox/Safari).
   - **(Rekomendasi)** Gunakan ekstensi seperti **Live Server** di Visual Studio Code agar tampilan dapat ter-*refresh* secara otomatis saat melakukan perubahan kode.

## 💡 Cara Penggunaan (Alur Aplikasi)

1. Buka aplikasi, lalu masuk ke menu **Dashboard** atau klik tombol **Jadwalkan Penjemputan**. Kamu akan diarahkan ke halaman **Login**.
2. Jika belum memiliki akun, klik **Daftar di sini** pada halaman Login.
3. Setelah login berhasil, masuk ke menu **Lokasi** untuk mencari dan memilih Bank Sampah tujuan yang berstatus "Buka".
4. Klik **Pilih & Jemput**, kamu akan diarahkan ke halaman **Jemput**.
5. Isi form penjemputan (Jenis sampah, estimasi berat, tanggal, dan unggah foto). Klik **Kirim Permintaan Jemput**.
6. Masuk ke **Dashboard** untuk melihat riwayat sampah yang baru disetor, jumlah poin yang bertambah, dan simulasi pengurangan karbon (CO₂).
7. Klik **Tarik Saldo Poin** di Dashboard untuk mencoba fitur simulasi *withdrawal* ke E-Wallet atau QRIS.

## ⚠️ Catatan Penting
- **Penyimpanan Data:** Karena aplikasi ini adalah *prototype/mockup*, semua data (Akun, Saldo, Riwayat) disimpan di dalam **`localStorage`** browser Anda. Jika Anda membersihkan *cache/history* browser atau menggunakan mode *Incognito/Private*, data akan hilang.
- **Simulasi API:** QRIS dihasilkan menggunakan API eksternal gratis, pastikan Anda terhubung ke internet agar gambar QR dan Peta Lokasi (Leaflet) dapat dirender dengan sempurna.
