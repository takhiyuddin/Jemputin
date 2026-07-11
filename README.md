# ♻️ Jemputin - Platform Penjemputan Sampah Digital

**Jemputin** adalah sebuah prototipe aplikasi berbasis web yang bertujuan untuk memudahkan masyarakat dalam mengelola, memilah, dan menyetorkan sampah (plastik, kardus, dan e-waste) ke Bank Sampah terdekat. Aplikasi ini menerapkan sistem *gamifikasi* di mana setiap sampah yang disetorkan akan menghasilkan poin yang dapat dicairkan menjadi saldo E-Wallet atau Bank.

Aplikasi ini dibangun murni menggunakan **HTML, CSS, dan Vanilla JavaScript**, dengan memanfaatkan **LocalStorage** sebagai simulasi *database* di sisi klien (browser).

---

## ✨ Fitur Utama

- 🔐 **Autentikasi Pengguna:** Sistem Login dan Register sederhana (tersimpan di *LocalStorage*).
- 📊 **Dashboard Interaktif:** Menampilkan ringkasan total poin, berat sampah (Kg), emisi CO2 yang berhasil dicegah, serta grafik tren setoran menggunakan *Chart.js*.
- 📍 **Peta Lokasi Bank Sampah:** Direktori dan peta interaktif (menggunakan *Leaflet.js*) untuk mencari mitra Bank Sampah terdekat yang sedang beroperasi.
- 🚚 **Jadwal Penjemputan:** Formulir *request* penjemputan sampah lengkap dengan pemilihan jenis sampah, estimasi berat, alamat, dan unggah foto bukti.
- 💸 **Pencairan Saldo (Withdrawal):** Simulasi penarikan poin menjadi Rupiah melalui berbagai metode:
  - Transfer Bank (BCA, BNI, Mandiri, dll).
  - E-Wallet (GoPay, OVO, DANA, ShopeePay).
  - QRIS (menampilkan *mockup* QR Code dinamis).
- 📚 **Modul Edukasi:** Kumpulan artikel bergaya *Bento Grid* dan tampilan blog modern untuk mengedukasi pengguna tentang lingkungan, E-Waste, dan Ekonomi Sirkular.

---

## 🛠️ Teknologi yang Digunakan

**Frontend Core:**
- HTML5
- CSS3 (Custom Properties, Flexbox, CSS Grid)
- Vanilla JavaScript (ES6+)

**Framework & Library:**
- [Bootstrap v5.3.0](https://getbootstrap.com/) - Framework CSS
- [Bootstrap Icons](https://icons.getbootstrap.com/) - Ikon antarmuka
- [Chart.js](https://www.chartjs.org/) - Visualisasi data/grafik di Dashboard
- [Leaflet.js](https://leafletjs.com/) - Peta interaktif untuk lokasi Bank Sampah

**Font & Assets:**
- Font: [Inter](https://fonts.google.com/specimen/Inter) by Google Fonts

---

## 📂 Struktur File (Navigasi Halaman)

- `register.html` - Halaman pendaftaran akun baru.
- `login.html` - Halaman masuk (*login*).
- `dashboard.html` - Dasbor utama pengguna (Statistik, riwayat penjemputan, penarikan saldo).
- `pickup.html` - Halaman form jadwal penjemputan sampah.
- `locations.html` - Halaman direktori dan peta lokasi mitra Bank Sampah.
- `edukasi.html` - Halaman artikel dan video edukasi lingkungan.
- *(Opsional: `index.html` - Landing page utama yang mengarahkan ke halaman-halaman di atas).*

---

## 🚀 Cara Menjalankan Project (Local Development)

Karena project ini dibangun murni di sisi *frontend* (Client-side), Anda tidak perlu menginstal Node.js atau database eksternal.

1. **Clone atau Download** repository / folder project ini ke komputer Anda.
2. Buka folder project tersebut di Code Editor favorit Anda (seperti **VS Code**).
3. **Sangat Disarankan:** Gunakan ekstensi **Live Server** di VS Code agar *LocalStorage* dan perpindahan halaman berfungsi dengan optimal.
   - Klik kanan pada `login.html` atau `register.html`, lalu pilih *"Open with Live Server"*.
4. **Alur Uji Coba:**
   - Mulai dari `register.html` untuk membuat akun percobaan.
   - Lakukan login di `login.html` menggunakan akun yang baru dibuat.
   - Anda akan diarahkan ke `dashboard.html`. Jelajahi fitur peta, edukasi, dan cobalah menjadwalkan penjemputan sampah untuk melihat saldo poin Anda bertambah!

---

## ⚠️ Catatan Pengembang (Disclaimer)

- **Penyimpanan Data:** Seluruh data pengguna, riwayat sampah, dan poin disimpan di dalam **Browser LocalStorage**. Jika Anda menghapus *cache/history* browser, maka data di dalam aplikasi ini akan hilang.
- **Simulasi (Mockup):** Fitur pencairan dana (termasuk *generate* QRIS dan integrasi bank) hanyalah sebatas simulasi UI/UX dan tidak terhubung dengan *Payment Gateway* asli (seperti Midtrans atau Xendit). Foto timbangan sampah dikonversi menjadi format `Base64` untuk ditampilkan secara lokal.
- **Responsivitas:** UI telah dioptimalkan untuk perangkat Desktop, Tablet, dan Mobile.

---

## 🎨 Tampilan UI (Screenshots)
*(Tambahkan gambar screenshot dari aplikasi Anda di dalam folder `assets` dan tautkan di sini untuk mempercantik README)*

<!-- Contoh penulisan gambar: 
![Dashboard Screenshot](assets/screenshot-dashboard.png)
![Pickup Screenshot](assets/screenshot-pickup.png) 
-->

---

Dibuat dengan ❤️ untuk lingkungan yang lebih bersih.
