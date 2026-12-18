/**
 * Jemputin Unified API Client
 * Otomatis terhubung ke Backend SQLite (server.py) bila tersedia,
 * dan otomatis fallback ke engine offline terisolasi per akun jika dibuka statis (file:// / Live Server).
 */
(function (global) {
  "use strict";

  const U = global.JemputinUtils;
  const OFFLINE_DB_KEY = "jemputin_offline_db_v3";
  const SESSION_KEY = "jemputin_active_session_v3";
  let detectedMode = null; // "server" | "offline"
  let modePromise = null;

  async function detectMode() {
    if (detectedMode) return detectedMode;
    if (modePromise) return modePromise;
    modePromise = (async () => {
      if (!location.protocol.startsWith("http")) {
        detectedMode = "offline";
        return detectedMode;
      }
      try {
        const ctrl = new AbortController();
        const t = setTimeout(() => ctrl.abort(), 1400);
        const res = await fetch("/api/health", { signal: ctrl.signal, cache: "no-store" });
        clearTimeout(t);
        if (res.ok) {
          const j = await res.json();
          if (j && j.ok) {
            detectedMode = "server";
            return detectedMode;
          }
        }
      } catch (_) {}
      detectedMode = "offline";
      return detectedMode;
    })();
    return modePromise;
  }

  function getMode() {
    return detectedMode || "server";
  }

  async function req(method, url, body) {
    const opts = {
      method,
      credentials: "include",
      headers: { "Content-Type": "application/json" },
    };
    const token = sessionStorage.getItem("jemputin_token") || localStorage.getItem("jemputin_token");
    if (token) opts.headers["Authorization"] = "Bearer " + token;
    if (body !== undefined) opts.body = JSON.stringify(body);

    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `Permintaan gagal (${res.status})`);
    }
    return data;
  }

  // ==================== OFFLINE FALLBACK ENGINE (PARITAS PENUH DENGAN SERVER.PY) ====================
  async function initOfflineDB() {
    const raw = localStorage.getItem(OFFLINE_DB_KEY);
    if (raw) {
      try {
        return JSON.parse(raw);
      } catch (_) {}
    }

    const now = new Date().toISOString();
    const today = new Date();
    const offsetDate = (days) => {
      const d = new Date(today);
      d.setDate(d.getDate() + days);
      return U.toLocalISODate(d);
    };

    const mkHash = async (pwd, salt) => await U.sha256Hex(salt + ":" + pwd);
    const rates = [
      { category: "Plastik", label: "Plastik & Botol PET", points_per_kg: 3500, co2_per_kg: 1.5, unit: "Kg", color: "#0284c7", bg_color: "#e0f2fe" },
      { category: "Kardus", label: "Kardus & Kertas", points_per_kg: 2000, co2_per_kg: 0.9, unit: "Kg", color: "#b45309", bg_color: "#fef3c7" },
      { category: "Kaca", label: "Botol & Kemasan Kaca", points_per_kg: 1500, co2_per_kg: 0.6, unit: "Kg", color: "#0f766e", bg_color: "#ccfbf1" },
      { category: "Logam", label: "Kaleng & Logam Bekas", points_per_kg: 5000, co2_per_kg: 2.8, unit: "Kg", color: "#475569", bg_color: "#f1f5f9" },
      { category: "Minyak Jelantah", label: "Minyak Jelantah (UCO)", points_per_kg: 6000, co2_per_kg: 2.5, unit: "Liter", color: "#ca8a04", bg_color: "#fef9c3" },
      { category: "Elektronik", label: "E-Waste (Elektronik)", points_per_kg: 8500, co2_per_kg: 3.2, unit: "Kg", color: "#be123c", bg_color: "#ffe4e6" },
    ];

    const partners = [
      { id: 1, name: "Bank Sampah Condongcatur", address: "Jl. Ring Road Utara No. 18, Condongcatur, Depok, Sleman", district: "Depok", lat: -7.755, lng: 110.395, open_hour: 8, close_hour: 17, open_days: [1, 2, 3, 4, 5, 6], accepted_types: ["Plastik", "Kardus", "Kaca", "Logam", "Minyak Jelantah", "Elektronik"], daily_capacity_kg: 400, phone: "0812-2701-1101", rating_avg: 4.9, rating_count: 48, is_active: true },
      { id: 2, name: "Bank Sampah Maguwo Lestari", address: "Jl. Tajem Raya, Maguwoharjo, Depok, Sleman", district: "Depok", lat: -7.765, lng: 110.415, open_hour: 8, close_hour: 16, open_days: [1, 2, 3, 4, 5, 6], accepted_types: ["Plastik", "Kardus", "Kaca", "Logam", "Minyak Jelantah"], daily_capacity_kg: 300, phone: "0812-2701-1102", rating_avg: 4.8, rating_count: 35, is_active: true },
      { id: 3, name: "EcoWaste Seturan", address: "Kawasan Seturan Raya, Caturtunggal, Depok, Sleman", district: "Depok", lat: -7.769, lng: 110.408, open_hour: 9, close_hour: 18, open_days: [1, 2, 3, 4, 5], accepted_types: ["Plastik", "Kardus", "Elektronik", "Logam"], daily_capacity_kg: 350, phone: "0812-2701-1103", rating_avg: 4.7, rating_count: 29, is_active: true },
      { id: 4, name: "Bank Sampah Babarsari", address: "Jl. Babarsari No. 44, Caturtunggal, Depok, Sleman", district: "Depok", lat: -7.778, lng: 110.414, open_hour: 8, close_hour: 17, open_days: [1, 2, 3, 4, 5, 6], accepted_types: ["Plastik", "Kardus", "Kaca", "Logam", "Elektronik"], daily_capacity_kg: 320, phone: "0812-2701-1104", rating_avg: 4.8, rating_count: 41, is_active: true },
      { id: 5, name: "Bank Sampah APEL", address: "Gempol, Condongcatur, Depok, Sleman", district: "Depok", lat: -7.7545, lng: 110.4066, open_hour: 8, close_hour: 16, open_days: [1, 2, 3, 4, 5, 6], accepted_types: ["Plastik", "Kardus", "Kaca", "Minyak Jelantah"], daily_capacity_kg: 250, phone: "0812-2701-1105", rating_avg: 4.9, rating_count: 52, is_active: true },
      { id: 6, name: "Bank Sampah Sawo Kecik", address: "Wedomartani, Ngemplak, Sleman", district: "Ngemplak", lat: -7.7455, lng: 110.4135, open_hour: 8, close_hour: 15, open_days: [2, 4, 6], accepted_types: ["Plastik", "Kardus", "Logam"], daily_capacity_kg: 200, phone: "0812-2701-1106", rating_avg: 4.6, rating_count: 19, is_active: true },
      { id: 7, name: "Bank Sampah Sumber Rejeki", address: "Ngabean Wetan, Condongcatur, Depok, Sleman", district: "Depok", lat: -7.7432, lng: 110.3998, open_hour: 7, close_hour: 17, open_days: [0, 1, 2, 3, 4, 5, 6], accepted_types: ["Plastik", "Kardus", "Kaca", "Logam", "Minyak Jelantah"], daily_capacity_kg: 280, phone: "0812-2701-1107", rating_avg: 4.8, rating_count: 31, is_active: true },
      { id: 8, name: "Bank Sampah Ceria", address: "Perumnas Condongcatur Blok C, Depok, Sleman", district: "Depok", lat: -7.7573, lng: 110.4068, open_hour: 8, close_hour: 17, open_days: [1, 2, 3, 4, 5, 6], accepted_types: ["Plastik", "Kardus", "Kaca", "Logam", "Elektronik"], daily_capacity_kg: 300, phone: "0812-2701-1108", rating_avg: 4.9, rating_count: 37, is_active: true },
      { id: 9, name: "Bank Sampah Wimalandaru", address: "Karang Gayam, Caturtunggal, Depok, Sleman", district: "Depok", lat: -7.7632, lng: 110.3872, open_hour: 8, close_hour: 16, open_days: [1, 2, 3, 4, 5, 6], accepted_types: ["Plastik", "Kardus", "Minyak Jelantah", "Elektronik"], daily_capacity_kg: 260, phone: "0812-2701-1109", rating_avg: 4.7, rating_count: 24, is_active: true },
    ];

    const users = [
      {
        id: 1, nama: "Andi Nugraha", username: "andi", email: "andi@jemputin.id", phone: "081234567890",
        salt: "s_andi", password_hash: await mkHash("Jemputin123!", "s_andi"),
        pin_salt: "p_andi", pin_hash: await mkHash("123456", "p_andi"),
        role: "nasabah", default_address: "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman",
        saved_addresses: [
          { label: "Rumah Utama", address: "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman", lat: -7.7565, lng: 110.3982 },
          { label: "Kantor", address: "Jl. Kaliurang KM 6,5, Depok, Sleman", lat: -7.7512, lng: 110.3845 },
        ],
        saved_accounts: [
          { method: "Transfer Bank", provider: "BCA", account: "1234567890", holder: "Andi Nugraha" },
          { method: "E-Wallet", provider: "GoPay", account: "081234567890", holder: "Andi Nugraha" },
        ],
        referral_code: "JEMPUT-ANDI26", bonus_points: 2500, streak_weeks: 4, created_at: now,
      },
      {
        id: 2, nama: "Raka Pratama (Kurir)", username: "kurir1", email: "kurir1@jemputin.id", phone: "081298765432",
        salt: "s_kurir", password_hash: await mkHash("Kurir123!", "s_kurir"),
        pin_salt: "p_kurir", pin_hash: await mkHash("123456", "p_kurir"),
        role: "kurir", default_address: "Hub Condongcatur", saved_addresses: [], saved_accounts: [],
        referral_code: "JEMPUT-KURIR1", bonus_points: 0, streak_weeks: 1, created_at: now,
      },
      {
        id: 3, nama: "Sari Lestari (Admin Mitra)", username: "admin", email: "admin@jemputin.id", phone: "081122334455",
        salt: "s_admin", password_hash: await mkHash("Admin123!", "s_admin"),
        pin_salt: "p_admin", pin_hash: await mkHash("123456", "p_admin"),
        role: "admin", default_address: "Kantor Pusat Jemputin", saved_addresses: [], saved_accounts: [],
        referral_code: "JEMPUT-ADMIN1", bonus_points: 0, streak_weeks: 1, created_at: now,
      },
      {
        id: 4, nama: "Siti Rahmawati", username: "siti", email: "siti@jemputin.id", phone: "081345678901",
        salt: "s_siti", password_hash: await mkHash("Jemputin123!", "s_siti"),
        pin_salt: "p_siti", pin_hash: await mkHash("123456", "p_siti"),
        role: "nasabah", default_address: "Perumnas Condongcatur", saved_addresses: [], saved_accounts: [],
        referral_code: "JEMPUT-SITI26", bonus_points: 1500, streak_weeks: 6, created_at: now,
      },
    ];

    const pickups = [
      {
        id: 1, order_code: "JMP-2026-1001", user_id: 1, courier_id: 2, partner_id: 1,
        pickup_address: "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman", lat: -7.7565, lng: 110.3982,
        pickup_date: offsetDate(-5), time_slot: "Pagi (08:00 - 11:00)", status: "Selesai",
        estimated_weight_kg: 10.5, actual_weight_kg: 11.0, estimated_points: 34500, actual_points: 36500, co2_saved_kg: 15.9,
        user_photo_url: "", courier_photo_url: "", notes: "", cancel_reason: "",
        items: [
          { id: 1, category: "Plastik", estimated_kg: 6.0, actual_kg: 6.5, points_rate: 3500, co2_rate: 1.5 },
          { id: 2, category: "Kardus", estimated_kg: 4.5, actual_kg: 4.5, points_rate: 2000, co2_rate: 0.9 },
        ],
        review: null, created_at: now, updated_at: now,
      },
      {
        id: 2, order_code: "JMP-2026-1002", user_id: 1, courier_id: 2, partner_id: 5,
        pickup_address: "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman", lat: -7.7565, lng: 110.3982,
        pickup_date: offsetDate(-2), time_slot: "Siang (13:00 - 16:00)", status: "Selesai",
        estimated_weight_kg: 8.0, actual_weight_kg: 8.2, estimated_points: 53500, actual_points: 55200, co2_saved_kg: 21.8,
        user_photo_url: "", courier_photo_url: "", notes: "", cancel_reason: "",
        items: [
          { id: 3, category: "Elektronik", estimated_kg: 4.0, actual_kg: 4.2, points_rate: 8500, co2_rate: 3.2 },
          { id: 4, category: "Minyak Jelantah", estimated_kg: 2.0, actual_kg: 2.0, points_rate: 6000, co2_rate: 2.5 },
          { id: 5, category: "Plastik", estimated_kg: 2.0, actual_kg: 2.0, points_rate: 3500, co2_rate: 1.5 },
        ],
        review: null, created_at: now, updated_at: now,
      },
      {
        id: 3, order_code: "JMP-2026-1003", user_id: 1, courier_id: 2, partner_id: 1,
        pickup_address: "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman", lat: -7.7565, lng: 110.3982,
        pickup_date: offsetDate(-1), time_slot: "Pagi (08:00 - 11:00)", status: "Timbang & Verifikasi",
        estimated_weight_kg: 5.5, actual_weight_kg: 5.8, estimated_points: 19750, actual_points: 0, co2_saved_kg: 9.6,
        user_photo_url: "", courier_photo_url: "", notes: "", cancel_reason: "",
        items: [
          { id: 6, category: "Logam", estimated_kg: 2.5, actual_kg: 2.8, points_rate: 5000, co2_rate: 2.8 },
          { id: 7, category: "Kaca", estimated_kg: 3.0, actual_kg: 3.0, points_rate: 1500, co2_rate: 0.6 },
        ],
        review: null, created_at: now, updated_at: now,
      },
      {
        id: 4, order_code: "JMP-2026-1004", user_id: 4, courier_id: 2, partner_id: 8,
        pickup_address: "Perumnas Condongcatur, Sleman", lat: -7.7573, lng: 110.4068,
        pickup_date: offsetDate(-3), time_slot: "Pagi (08:00 - 11:00)", status: "Selesai",
        estimated_weight_kg: 24.0, actual_weight_kg: 24.5, estimated_points: 82000, actual_points: 84500, co2_saved_kg: 37.2,
        user_photo_url: "", courier_photo_url: "", notes: "", cancel_reason: "",
        items: [{ id: 8, category: "Plastik", estimated_kg: 24.5, actual_kg: 24.5, points_rate: 3500, co2_rate: 1.5 }],
        review: null, created_at: now, updated_at: now,
      },
    ];

    const withdrawals = [
      {
        id: 1, ref_code: "XND-2026-88412", user_id: 1, method: "Transfer Bank", provider: "BCA",
        account_number_masked: "••••7890", account_holder: "Andi Nugraha", amount: 25000,
        status: "Berhasil", gateway: "Midtrans Iris Bank Payout (Simulasi)",
        note: "Transfer berhasil ke BCA", created_at: now, updated_at: now,
      },
    ];

    const articles = [
      {
        id: 1, slug: "ekonomi-sirkular-era-modern", title: "Mengapa Ekonomi Sirkular Sangat Penting di Era Modern?",
        category: "Pilihan Editor", badge_class: "badge-editor", read_time: "5 Menit Baca",
        image_url: "https://images.unsplash.com/photo-1532996122724-e3c354a0b15b?auto=format&fit=crop&w=1200&q=80",
        video_url: "https://www.youtube.com/embed/OasbYWF4_S8",
        excerpt: "Ekonomi sirkular adalah model produksi dan konsumsi yang melibatkan berbagi, memperbaiki, dan mendaur ulang material agar limbah mendekati nol.",
        content_html: "<p>Model ekonomi linier (Ambil, Buat, Buang) tidak lagi berkelanjutan. Ekonomi sirkular memaksimalkan siklus material melalui perbaikan, guna ulang, dan daur ulang terstruktur.</p><h3>Tiga Prinsip Utama</h3><ul><li><strong>Menghilangkan Limbah & Polusi</strong></li><li><strong>Mengedarkan Produk & Material</strong></li><li><strong>Meregenerasi Alam</strong></li></ul>",
        quiz: [
          { q: "Apa fokus utama ekonomi sirkular?", options: ["Menambah volume TPA", "Memperpanjang siklus material dan menekan limbah", "Membakar sampah"], answer: 1 },
          { q: "Manakah yang BUKAN prinsip ekonomi sirkular?", options: ["Mengurangi polusi", "Membuang setelah sekali pakai", "Meregenerasi alam"], answer: 1 },
          { q: "Peran nasabah di Jemputin adalah...", options: ["Memilah dan menyetor sampah daur ulang", "Mencampur semua limbah", "Membuang ke sungai"], answer: 0 },
        ],
        quiz_points: 500, created_at: now,
      },
      {
        id: 2, slug: "mengenal-7-kode-jenis-plastik", title: "Mengenal 7 Kode Jenis Plastik dan Artinya",
        category: "Wawasan", badge_class: "badge-wawasan", read_time: "6 Menit Baca",
        image_url: "https://images.unsplash.com/photo-1595278069441-2cf29f8005a4?auto=format&fit=crop&w=1200&q=80",
        video_url: "",
        excerpt: "Daftar lengkap 7 kode resin plastik dari angka 1 (PETE) hingga 7 (Other) agar pilah sampah di rumah semakin tepat.",
        content_html: "<p>Angka 1–7 di dalam simbol segitiga menunjukkan jenis resin polimer plastik:</p><ul><li><strong>1 - PET/PETE:</strong> Botol air mineral, sangat mudah didaur ulang.</li><li><strong>2 - HDPE:</strong> Botol sampo & deterjen, tebal dan bernilai tinggi.</li><li><strong>3 - PVC:</strong> Pipa & pembungkus kabel, sulit didaur ulang.</li><li><strong>4 - LDPE:</strong> Kantong belanja tipis, butuh fasilitas khusus.</li><li><strong>5 - PP:</strong> Wadah makanan tahan panas & tutup botol, aman dan bernilai baik.</li><li><strong>6 - PS (Polystyrene):</strong> Styrofoam & sendok sekali pakai, sangat sulit didaur ulang.</li><li><strong>7 - Other:</strong> Polikarbonat, saset multilayer, & campuran resin lain.</li></ul>",
        quiz: [
          { q: "Kode plastik 6 (PS) umumnya ditemukan pada...", options: ["Botol air mineral", "Styrofoam wadah makanan", "Pipa PVC"], answer: 1 },
          { q: "Tiga kode plastik paling bernilai untuk daur ulang adalah...", options: ["1, 2, dan 5", "3, 6, dan 7", "Hanya 7"], answer: 0 },
          { q: "Arti kode 7 (Other) adalah...", options: ["Selalu organik", "Campuran resin lain seperti polikarbonat/saset multilayer", "Khusus kaca"], answer: 1 },
        ],
        quiz_points: 750, created_at: now,
      },
      {
        id: 3, slug: "panduan-pemula-memilah-sampah", title: "Panduan Pemula Memilah Sampah di Rumah Tanpa Ribet",
        category: "Tips & Trik", badge_class: "badge-tips", read_time: "4 Menit Baca",
        image_url: "https://images.unsplash.com/photo-1604187351574-c75ca79f5807?auto=format&fit=crop&w=1200&q=80",
        video_url: "",
        excerpt: "Langkah sederhana memisahkan organik, anorganik daur ulang, dan residu dari dapur dengan prinsip Bilas-Keringkan-Pipihkan.",
        content_html: "<p>Siapkan 3 wadah dasar: Organik, Anorganik Daur Ulang (bersih & kering), serta Residu/B3. Biasakan membilas botol dan melipat kardus sebelum dijemput kurir Jemputin.</p>",
        quiz: [
          { q: "Mengapa botol perlu dibilas sebelum disetor?", options: ["Mencegah bau, semut, dan kontaminasi", "Agar lebih berat", "Agar warna pudar"], answer: 0 },
          { q: "Contoh sampah anorganik daur ulang adalah...", options: ["Sisa nasi", "Kardus kering & botol PET", "Tisu basah"], answer: 1 },
          { q: "Manfaat memipihkan botol dan melipat kardus adalah...", options: ["Menghemat ruang simpan", "Mengurangi poin", "Merusak bahan"], answer: 0 },
        ],
        quiz_points: 500, created_at: now,
      },
      {
        id: 4, slug: "bahaya-tersembunyi-sampah-elektronik", title: "Bahaya Tersembunyi Sampah Elektronik di Laci Anda",
        category: "E-Waste", badge_class: "badge-ewaste", read_time: "3 Menit Baca",
        image_url: "https://images.unsplash.com/photo-1550009158-9ebf69173e03?auto=format&fit=crop&w=1200&q=80",
        video_url: "",
        excerpt: "Kabel, baterai, dan ponsel rusak mengandung logam berat seperti timbal dan merkuri yang mencemari air tanah.",
        content_html: "<p>Jangan buang baterai atau perangkat elektronik ke sampah biasa. Hapus data pribadi dan setorkan lewat kategori E-Waste di Jemputin.</p>",
        quiz: [], quiz_points: 0, created_at: now,
      },
      {
        id: 5, slug: "sisa-makanan-menjadi-emas-hitam", title: "Mengubah Sisa Makanan Menjadi 'Emas Hitam'",
        category: "Organik", badge_class: "badge-organik", read_time: "4 Menit Baca",
        image_url: "https://images.unsplash.com/photo-1550989460-0adf9ea622e2?auto=format&fit=crop&w=1200&q=80",
        video_url: "",
        excerpt: "Kombinasikan material hijau (nitrogen) dan coklat (karbon) untuk menghasilkan kompos subur dalam 4–6 minggu.",
        content_html: "<p>Gunakan perbandingan 1 bagian material hijau dan 2 bagian material coklat dalam wadah beraerasi. Aduk tiap minggu agar tidak berbau.</p>",
        quiz: [], quiz_points: 0, created_at: now,
      },
      {
        id: 6, slug: "dampak-sampah-pada-suhu-bumi", title: "Dampak Nyata Tumpukan Sampah pada Suhu Bumi",
        category: "Berita", badge_class: "badge-berita", read_time: "4 Menit Baca",
        image_url: "https://images.unsplash.com/photo-1611284446314-60a58ac0deb9?auto=format&fit=crop&w=1200&q=80",
        video_url: "",
        excerpt: "Dekomposisi anaerobik di TPA melepaskan gas metana 25–28x lebih kuat dari CO2.",
        content_html: "<p>Mengurangi timbulan sampah TPA dan menghentikan pembakaran plastik terbuka membantu menekan emisi gas rumah kaca secara nyata.</p>",
        quiz: [], quiz_points: 0, created_at: now,
      },
    ];

    const notifications = [
      { id: 1, user_id: 1, title: "Poin Setoran Masuk!", message: "Order JMP-2026-1002 telah diverifikasi mitra (+55.200 poin).", type: "success", link: "dashboard.html", is_read: 0, created_at: now },
      { id: 2, user_id: 1, title: "Menunggu Verifikasi Mitra", message: "Kurir mencatat 5,8 Kg pada order JMP-2026-1003.", type: "info", link: "dashboard.html", is_read: 0, created_at: now },
    ];

    const db = {
      users,
      partners,
      rates,
      pickups,
      withdrawals,
      articles,
      quiz_attempts: [],
      notifications,
      newsletter: [],
      otps: {},
    };
    saveOfflineDB(db);
    return db;
  }

  function saveOfflineDB(db) {
    try {
      localStorage.setItem(OFFLINE_DB_KEY, JSON.stringify(db));
    } catch (e) {
      throw new Error("Kapasitas penyimpanan browser penuh. Hapus sebagian cache atau jalankan server.py untuk penyimpanan penuh.");
    }
  }

  function getOfflineSessionUserId() {
    const raw = sessionStorage.getItem(SESSION_KEY) || localStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    try {
      const parsed = JSON.parse(raw);
      if (parsed.expires_at && parsed.expires_at < new Date().toISOString()) {
        sessionStorage.removeItem(SESSION_KEY);
        localStorage.removeItem(SESSION_KEY);
        return null;
      }
      return parsed.user_id;
    } catch (_) {
      return null;
    }
  }

  function stripSensitiveUser(u) {
    return {
      id: u.id, nama: u.nama, username: u.username, email: u.email, phone: u.phone,
      role: u.role, default_address: u.default_address || "",
      saved_addresses: u.saved_addresses || [], saved_accounts: u.saved_accounts || [],
      referral_code: u.referral_code, bonus_points: u.bonus_points || 0,
      streak_weeks: u.streak_weeks || 1, has_pin: Boolean(u.pin_hash), created_at: u.created_at,
    };
  }

  function computeOfflineSummary(db, userId) {
    const user = db.users.find((u) => u.id === userId);
    const done = db.pickups.filter((p) => p.user_id === userId && p.status === "Selesai");
    const pending = db.pickups.filter(
      (p) => p.user_id === userId && ["Menunggu Konfirmasi", "Kurir Ditugaskan", "Kurir Menuju Lokasi", "Timbang & Verifikasi"].includes(p.status)
    );
    const wd = db.withdrawals.filter((w) => w.user_id === userId && ["Diproses", "Berhasil"].includes(w.status));
    const earned = done.reduce((s, p) => s + (p.actual_points || 0), 0) + (user ? user.bonus_points || 0 : 0);
    const withdrawn = wd.reduce((s, w) => s + (w.amount || 0), 0);
    return {
      active_balance: Math.max(0, earned - withdrawn),
      pending_points: pending.reduce((s, p) => s + (p.estimated_points || 0), 0),
      pending_orders: pending.length,
      completed_orders: done.length,
      total_weight_kg: Number(done.reduce((s, p) => s + (p.actual_weight_kg ?? p.estimated_weight_kg ?? 0), 0).toFixed(2)),
      total_co2_kg: Number(done.reduce((s, p) => s + (p.co2_saved_kg || 0), 0).toFixed(2)),
      bonus_points: user ? user.bonus_points || 0 : 0,
      withdrawn_total: withdrawn,
      streak_weeks: user ? user.streak_weeks || 1 : 1,
      referral_code: user ? user.referral_code : "",
    };
  }

  function enrichOfflinePickup(db, p) {
    const partner = db.partners.find((x) => x.id === p.partner_id);
    const user = db.users.find((x) => x.id === p.user_id);
    const courier = p.courier_id ? db.users.find((x) => x.id === p.courier_id) : null;
    return {
      ...p,
      user_name: user ? user.nama : "-",
      user_phone: user ? user.phone : "-",
      courier_name: courier ? courier.nama : null,
      courier_phone: courier ? courier.phone : null,
      partner_name: partner ? partner.name : "-",
      partner_address: partner ? partner.address : "-",
    };
  }

  // ==================== PUBLIC API METHODS ====================
  const API = {
    getMode,
    detectMode,

    async getMe() {
      if ((await detectMode()) === "server") return req("GET", "/api/auth/me");
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      if (!uid) return { user: null };
      const u = db.users.find((x) => x.id === uid);
      if (!u) return { user: null };
      return { user: stripSensitiveUser(u), summary: computeOfflineSummary(db, u.id) };
    },

    async register(payload) {
      if ((await detectMode()) === "server") return req("POST", "/api/auth/register", payload);
      const db = await initOfflineDB();
      const nama = String(payload.nama || "").trim();
      const username = String(payload.username || "").trim().toLowerCase();
      const email = String(payload.email || "").trim().toLowerCase();
      const phone = String(payload.phone || "").trim();
      const password = String(payload.password || "");
      const pin = String(payload.pin || "").trim();

      if (nama.length < 2) throw new Error("Nama lengkap minimal 2 karakter.");
      if (!/^[a-z0-9_.-]{3,30}$/.test(username)) throw new Error("Username 3–30 karakter (huruf kecil, angka, titik, atau garis bawah).");
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw new Error("Format alamat email tidak valid.");
      if (!/^(08|628)[0-9]{8,12}$/.test(phone)) throw new Error("Nomor WhatsApp harus diawali 08/628 (10–14 digit).");
      if (password.length < 8) throw new Error("Password minimal 8 karakter.");
      if (pin && !/^[0-9]{6}$/.test(pin)) throw new Error("PIN pencairan harus 6 digit angka.");

      if (db.users.some((u) => u.username.toLowerCase() === username || u.email.toLowerCase() === email)) {
        throw new Error("Username atau email sudah terdaftar.");
      }
      const salt = "s_" + Math.random().toString(36).slice(2);
      const pinSalt = "p_" + Math.random().toString(36).slice(2);
      const newId = db.users.reduce((m, u) => Math.max(m, u.id), 0) + 1;
      let bonus = 0;
      const refCodeIn = String(payload.referral_code || "").trim().toUpperCase();
      if (refCodeIn) {
        const owner = db.users.find((u) => u.referral_code === refCodeIn);
        if (owner) {
          owner.bonus_points = (owner.bonus_points || 0) + 2000;
          bonus = 2000;
        }
      }
      db.users.push({
        id: newId, nama, username, email, phone, salt,
        password_hash: await U.sha256Hex(salt + ":" + password),
        pin_salt: pinSalt, pin_hash: await U.sha256Hex(pinSalt + ":" + (pin || "123456")),
        role: "nasabah", default_address: String(payload.default_address || "").trim(),
        saved_addresses: payload.default_address ? [{ label: "Alamat Utama", address: payload.default_address }] : [],
        saved_accounts: [], referral_code: "JEMPUT-" + username.slice(0, 5).toUpperCase() + Math.floor(100 + Math.random() * 900),
        bonus_points: bonus, streak_weeks: 1, created_at: new Date().toISOString(),
      });
      saveOfflineDB(db);
      return { message: "Pendaftaran berhasil! Silakan masuk." };
    },

    async login(payload) {
      if ((await detectMode()) === "server") {
        const res = await req("POST", "/api/auth/login", payload);
        if (res.token) {
          if (payload.remember) localStorage.setItem("jemputin_token", res.token);
          else sessionStorage.setItem("jemputin_token", res.token);
        }
        return res;
      }
      const db = await initOfflineDB();
      const iden = String(payload.username || "").trim().toLowerCase();
      const u = db.users.find((x) => x.username.toLowerCase() === iden || x.email.toLowerCase() === iden);
      if (!u) throw new Error("Username/email atau password salah.");
      const h = await U.sha256Hex(u.salt + ":" + payload.password);
      if (h !== u.password_hash) throw new Error("Username/email atau password salah.");
      const exp = new Date(Date.now() + (payload.remember ? 30 : 1) * 86400000).toISOString();
      const sess = JSON.stringify({ user_id: u.id, expires_at: exp });
      if (payload.remember) localStorage.setItem(SESSION_KEY, sess);
      else sessionStorage.setItem(SESSION_KEY, sess);
      return { user: stripSensitiveUser(u) };
    },

    async logout() {
      sessionStorage.removeItem("jemputin_token");
      localStorage.removeItem("jemputin_token");
      sessionStorage.removeItem(SESSION_KEY);
      localStorage.removeItem(SESSION_KEY);
      if ((await detectMode()) === "server") {
        try {
          await req("POST", "/api/auth/logout", {});
        } catch (_) {}
      }
      return { message: "Berhasil keluar." };
    },

    async forgotPassword(identifier) {
      if ((await detectMode()) === "server") return req("POST", "/api/auth/forgot-password", { identifier });
      const db = await initOfflineDB();
      const iden = String(identifier || "").trim().toLowerCase();
      const u = db.users.find((x) => x.username.toLowerCase() === iden || x.email.toLowerCase() === iden);
      if (!u) throw new Error("Akun tidak ditemukan.");
      const otp = String(Math.floor(100000 + Math.random() * 900000));
      db.otps[u.id] = otp;
      saveOfflineDB(db);
      return { message: `Kode OTP dibuat untuk ${u.email}.`, demo_otp: otp };
    },

    async resetPassword(payload) {
      if ((await detectMode()) === "server") return req("POST", "/api/auth/reset-password", payload);
      const db = await initOfflineDB();
      const iden = String(payload.identifier || "").trim().toLowerCase();
      const u = db.users.find((x) => x.username.toLowerCase() === iden || x.email.toLowerCase() === iden);
      if (!u || db.otps[u.id] !== String(payload.otp || "").trim()) throw new Error("Kode OTP tidak valid.");
      if (String(payload.new_password || "").length < 8) throw new Error("Password baru minimal 8 karakter.");
      u.password_hash = await U.sha256Hex(u.salt + ":" + payload.new_password);
      delete db.otps[u.id];
      saveOfflineDB(db);
      return { message: "Password berhasil diperbarui." };
    },

    async getPublicStats() {
      if ((await detectMode()) === "server") return req("GET", "/api/public-stats");
      const db = await initOfflineDB();
      const done = db.pickups.filter((p) => p.status === "Selesai");
      return {
        users: db.users.filter((u) => u.role === "nasabah").length,
        total_kg: Number(done.reduce((s, p) => s + (p.actual_weight_kg || p.estimated_weight_kg), 0).toFixed(1)),
        total_co2: Number(done.reduce((s, p) => s + (p.co2_saved_kg || 0), 0).toFixed(1)),
        partners: db.partners.filter((p) => p.is_active).length,
      };
    },

    async getRates() {
      if ((await detectMode()) === "server") return req("GET", "/api/rates");
      const db = await initOfflineDB();
      return { rates: db.rates };
    },

    async getPartners() {
      if ((await detectMode()) === "server") return req("GET", "/api/partners");
      const db = await initOfflineDB();
      return { partners: db.partners };
    },

    async getArticles() {
      if ((await detectMode()) === "server") return req("GET", "/api/articles");
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      return {
        articles: db.articles.map((a) => ({
          ...a,
          quiz_completed: uid ? db.quiz_attempts.some((q) => q.user_id === uid && q.article_id === a.id && q.passed) : false,
        })),
      };
    },

    async submitQuiz(articleId, answers) {
      if ((await detectMode()) === "server") return req("POST", `/api/articles/${articleId}/quiz`, { answers });
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      if (!uid) throw new Error("Silakan masuk untuk mengerjakan kuis dan meraih poin.");
      const art = db.articles.find((a) => a.id === Number(articleId));
      if (!art) throw new Error("Artikel tidak ditemukan.");
      if (!Array.isArray(answers) || answers.length !== art.quiz.length) throw new Error("Jawab seluruh pertanyaan kuis terlebih dahulu.");
      const score = art.quiz.reduce((s, q, i) => s + (Number(answers[i]) === Number(q.answer) ? 1 : 0), 0);
      const passed = score >= Math.max(1, art.quiz.length - 1);
      const already = db.quiz_attempts.some((x) => x.user_id === uid && x.article_id === art.id && x.passed);
      let awarded = 0;
      if (passed && !already) {
        awarded = art.quiz_points || 500;
        const u = db.users.find((x) => x.id === uid);
        u.bonus_points = (u.bonus_points || 0) + awarded;
        db.quiz_attempts.push({ user_id: uid, article_id: art.id, score, passed: true });
        db.notifications.unshift({ id: Date.now(), user_id: uid, title: "Bonus Kuis Edukasi!", message: `Lulus kuis '${art.title}' (+${awarded} poin).`, type: "success", link: "dashboard.html", is_read: 0, created_at: new Date().toISOString() });
        saveOfflineDB(db);
      }
      return { score, total: art.quiz.length, passed, points_awarded: awarded, message: passed ? `Skor ${score}/${art.quiz.length}! ${awarded ? "+" + awarded + " poin ditambahkan." : "Poin sudah pernah diklaim."}` : `Skor ${score}/${art.quiz.length}. Coba lagi!` };
    },

    async subscribeNewsletter(email) {
      if ((await detectMode()) === "server") return req("POST", "/api/newsletter", { email });
      const db = await initOfflineDB();
      const clean = String(email || "").trim().toLowerCase();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(clean)) throw new Error("Format email tidak valid.");
      if (db.newsletter.includes(clean)) throw new Error("Email ini sudah berlangganan.");
      db.newsletter.push(clean);
      saveOfflineDB(db);
      return { message: "Berhasil berlangganan buletin Jemputin!" };
    },

    async getDashboard() {
      if ((await detectMode()) === "server") return req("GET", "/api/dashboard");
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      if (!uid) throw new Error("Silakan masuk terlebih dahulu.");
      const u = db.users.find((x) => x.id === uid);
      const pickups = db.pickups.filter((p) => p.user_id === uid).sort((a, b) => b.created_at.localeCompare(a.created_at)).map((p) => enrichOfflinePickup(db, p));
      const withdrawals = db.withdrawals.filter((w) => w.user_id === uid).sort((a, b) => b.created_at.localeCompare(a.created_at));
      const leaderboard = db.users
        .filter((x) => x.role === "nasabah")
        .map((x) => {
          const s = computeOfflineSummary(db, x.id);
          return { id: x.id, nama: x.nama, total_kg: s.total_weight_kg, total_co2: s.total_co2_kg, streak_weeks: x.streak_weeks || 1, is_me: x.id === uid };
        })
        .sort((a, b) => b.total_kg - a.total_kg);
      const quiz_passed = db.quiz_attempts.filter((q) => q.user_id === uid && q.passed).length;
      return { user: stripSensitiveUser(u), summary: computeOfflineSummary(db, uid), pickups, withdrawals, rates: db.rates, leaderboard, quiz_passed };
    },

    async createPickup(payload) {
      if ((await detectMode()) === "server") return req("POST", "/api/pickups", payload);
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      if (!uid) throw new Error("Silakan masuk terlebih dahulu.");
      const partner = db.partners.find((p) => p.id === Number(payload.partner_id) && p.is_active);
      if (!partner) throw new Error("Silakan pilih mitra Bank Sampah yang aktif.");
      const addr = String(payload.pickup_address || "").trim();
      if (addr.length < 8) throw new Error("Alamat penjemputan minimal 8 karakter.");
      const today = U.toLocalISODate(new Date());
      if (!payload.pickup_date || payload.pickup_date < today) throw new Error("Tanggal penjemputan tidak boleh di masa lalu.");
      if (!Array.isArray(payload.items) || !payload.items.length) throw new Error("Tambahkan minimal satu jenis sampah.");
      if (!payload.photo) throw new Error("Unggah foto bukti sampah di atas timbangan.");

      const ratesMap = Object.fromEntries(db.rates.map((r) => [r.category, r]));
      let totalKg = 0, estPts = 0, estCo2 = 0;
      const items = payload.items.map((it, i) => {
        const r = ratesMap[it.category];
        if (!r) throw new Error(`Kategori sampah '${it.category}' tidak dikenal.`);
        const kg = Number(it.estimated_kg);
        if (!Number.isFinite(kg) || kg <= 0 || kg > 500) throw new Error(`Berat untuk ${it.category} harus antara 0,1 sampai 500.`);
        totalKg += kg;
        estPts += Math.round(kg * r.points_per_kg);
        estCo2 += kg * r.co2_per_kg;
        return { id: Date.now() + i, category: it.category, estimated_kg: Number(kg.toFixed(2)), actual_kg: null, points_rate: r.points_per_kg, co2_rate: r.co2_per_kg };
      });
      if (totalKg < 2) throw new Error("Total berat minimal 2 Kg.");
      const now = new Date().toISOString();
      const newP = {
        id: db.pickups.reduce((m, p) => Math.max(m, p.id), 0) + 1,
        order_code: `JMP-${new Date().getFullYear()}-${Math.floor(10000 + Math.random() * 89999)}`,
        user_id: uid, courier_id: null, partner_id: partner.id,
        pickup_address: addr, lat: payload.lat || null, lng: payload.lng || null,
        pickup_date: payload.pickup_date, time_slot: payload.time_slot, status: "Menunggu Konfirmasi",
        estimated_weight_kg: Number(totalKg.toFixed(2)), actual_weight_kg: null,
        estimated_points: estPts, actual_points: 0, co2_saved_kg: Number(estCo2.toFixed(2)),
        user_photo_url: payload.photo || "", courier_photo_url: "", notes: payload.notes || "", cancel_reason: "",
        items, review: null, created_at: now, updated_at: now,
      };
      db.pickups.unshift(newP);
      db.notifications.unshift({ id: Date.now(), user_id: uid, title: `Order ${newP.order_code} Dibuat`, message: "Menunggu konfirmasi kurir. Poin cair setelah verifikasi timbang ulang.", type: "info", link: "dashboard.html", is_read: 0, created_at: now });
      saveOfflineDB(db);
      return { pickup: enrichOfflinePickup(db, newP), message: "Permintaan penjemputan berhasil dijadwalkan!" };
    },

    async cancelPickup(id, reason) {
      if ((await detectMode()) === "server") return req("POST", `/api/pickups/${id}/cancel`, { reason });
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      const p = db.pickups.find((x) => x.id === Number(id) && x.user_id === uid);
      if (!p) throw new Error("Order tidak ditemukan.");
      if (!["Menunggu Konfirmasi", "Kurir Ditugaskan"].includes(p.status)) {
        throw new Error("Order yang sudah berjalan/selesai tidak dapat dibatalkan.");
      }
      p.status = "Dibatalkan";
      p.cancel_reason = reason || "Dibatalkan oleh nasabah";
      saveOfflineDB(db);
      return { message: "Order dibatalkan." };
    },

    async reschedulePickup(id, pickup_date, time_slot) {
      if ((await detectMode()) === "server") return req("POST", `/api/pickups/${id}/reschedule`, { pickup_date, time_slot });
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      const p = db.pickups.find((x) => x.id === Number(id) && x.user_id === uid);
      if (!p) throw new Error("Order tidak ditemukan.");
      if (!["Menunggu Konfirmasi", "Kurir Ditugaskan"].includes(p.status)) {
        throw new Error("Jadwal tidak dapat diubah karena kurir sudah menuju lokasi.");
      }
      if (!pickup_date || pickup_date < U.toLocalISODate(new Date())) throw new Error("Tanggal baru tidak boleh di masa lalu.");
      p.pickup_date = pickup_date;
      p.time_slot = time_slot;
      saveOfflineDB(db);
      return { message: "Jadwal diperbarui." };
    },

    async submitReview(id, rating, comment) {
      if ((await detectMode()) === "server") return req("POST", `/api/pickups/${id}/review`, { rating, comment });
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      const p = db.pickups.find((x) => x.id === Number(id) && x.user_id === uid);
      if (!p || p.status !== "Selesai") throw new Error("Ulasan hanya dapat diberikan untuk order yang sudah Selesai.");
      if (p.review) throw new Error("Anda sudah memberikan ulasan untuk order ini.");
      const r = Number(rating);
      if (!Number.isInteger(r) || r < 1 || r > 5) throw new Error("Rating harus 1 sampai 5 bintang.");
      p.review = { rating: r, comment: String(comment || "").trim(), created_at: new Date().toISOString() };
      saveOfflineDB(db);
      return { message: "Terima kasih atas ulasan Anda!" };
    },

    async createWithdrawal(payload) {
      if ((await detectMode()) === "server") return req("POST", "/api/withdrawals", payload);
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      const u = db.users.find((x) => x.id === uid);
      if (!u) throw new Error("Silakan masuk terlebih dahulu.");
      const pinH = await U.sha256Hex(u.pin_salt + ":" + String(payload.pin || "").trim());
      if (pinH !== u.pin_hash) throw new Error("PIN pencairan 6-digit salah. (PIN demo: 123456)");
      const method = String(payload.method || "").trim();
      const provider = String(payload.provider || "").trim();
      const account = String(payload.account || "").trim();
      if (!provider) throw new Error("Silakan pilih penyedia/tujuan pencairan terlebih dahulu.");
      const amount = Math.round(Number(payload.amount));
      const minAmt = ["Voucher Belanja", "Pulsa / Token PLN", "Donasi Pohon"].includes(method) ? 10000 : 50000;
      if (!Number.isFinite(amount) || amount < minAmt) throw new Error(`Minimal penarikan untuk ${method} adalah ${minAmt.toLocaleString("id-ID")} poin.`);
      const summary = computeOfflineSummary(db, uid);
      if (amount > summary.active_balance) throw new Error("Saldo poin tidak mencukupi.");
      if (method === "E-Wallet" && !/^(08|628)[0-9]{8,12}$/.test(account)) throw new Error("Nomor HP E-Wallet harus diawali 08/628 (10–14 digit).");
      if (method === "Transfer Bank" && !/^[0-9]{8,16}$/.test(account)) throw new Error("Nomor rekening harus 8–16 digit angka.");
      if (method === "Pulsa / Token PLN" && !/^[0-9]{10,14}$/.test(account)) throw new Error("Nomor HP / ID Pelanggan PLN harus 10–14 digit angka.");

      const now = new Date().toISOString();
      const instant = ["Voucher Belanja", "Donasi Pohon"].includes(method);
      const wd = {
        id: db.withdrawals.reduce((m, w) => Math.max(m, w.id), 0) + 1,
        ref_code: `XND-${new Date().getFullYear()}-${Math.floor(100000 + Math.random() * 899999)}`,
        user_id: uid, method, provider,
        account_number_masked: instant ? account || u.email : U.maskAccountNumber(account),
        account_holder: payload.holder || u.nama, amount,
        status: instant ? "Berhasil" : "Diproses",
        gateway: instant ? "Jemputin Eco-Reward" : "Xendit Payouts (Simulasi)",
        note: instant ? "Voucher/donasi berhasil diterbitkan" : "Menunggu persetujuan transfer admin",
        created_at: now, updated_at: now,
      };
      db.withdrawals.unshift(wd);
      saveOfflineDB(db);
      return { withdrawal: wd, message: "Permintaan pencairan berhasil dibuat!" };
    },

    async updateProfile(payload) {
      if ((await detectMode()) === "server") return req("PUT", "/api/profile", payload);
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      const u = db.users.find((x) => x.id === uid);
      if (!u) throw new Error("Silakan masuk terlebih dahulu.");
      Object.assign(u, {
        nama: payload.nama ?? u.nama,
        email: payload.email ?? u.email,
        phone: payload.phone ?? u.phone,
        default_address: payload.default_address ?? u.default_address,
        saved_addresses: payload.saved_addresses ?? u.saved_addresses,
        saved_accounts: payload.saved_accounts ?? u.saved_accounts,
      });
      saveOfflineDB(db);
      return { user: stripSensitiveUser(u), message: "Profil diperbarui." };
    },

    async changePassword(old_password, new_password) {
      if ((await detectMode()) === "server") return req("POST", "/api/profile/password", { old_password, new_password });
      const db = await initOfflineDB();
      const u = db.users.find((x) => x.id === getOfflineSessionUserId());
      if (!u) throw new Error("Silakan masuk terlebih dahulu.");
      if ((await U.sha256Hex(u.salt + ":" + old_password)) !== u.password_hash) throw new Error("Password lama salah.");
      if (String(new_password || "").length < 8) throw new Error("Password baru minimal 8 karakter.");
      u.password_hash = await U.sha256Hex(u.salt + ":" + new_password);
      saveOfflineDB(db);
      return { message: "Password berhasil diubah." };
    },

    async updatePin(password, pin) {
      if ((await detectMode()) === "server") return req("POST", "/api/profile/pin", { password, pin });
      const db = await initOfflineDB();
      const u = db.users.find((x) => x.id === getOfflineSessionUserId());
      if (!u) throw new Error("Silakan masuk terlebih dahulu.");
      if ((await U.sha256Hex(u.salt + ":" + password)) !== u.password_hash) throw new Error("Password konfirmasi salah.");
      if (!/^[0-9]{6}$/.test(String(pin || "").trim())) throw new Error("PIN pencairan harus tepat 6 digit angka.");
      u.pin_hash = await U.sha256Hex(u.pin_salt + ":" + pin);
      saveOfflineDB(db);
      return { message: "PIN 6-digit berhasil disimpan." };
    },

    async getNotifications() {
      if ((await detectMode()) === "server") return req("GET", "/api/notifications");
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      const list = db.notifications.filter((n) => n.user_id === uid);
      return { notifications: list, unread_count: list.filter((n) => !n.is_read).length };
    },

    async markNotificationsRead() {
      if ((await detectMode()) === "server") return req("POST", "/api/notifications/read-all", {});
      const db = await initOfflineDB();
      const uid = getOfflineSessionUserId();
      db.notifications.forEach((n) => {
        if (n.user_id === uid) n.is_read = 1;
      });
      saveOfflineDB(db);
      return { message: "Ditandai dibaca." };
    },

    async globalSearch(q) {
      if ((await detectMode()) === "server") {
        try {
          return await req("GET", `/api/search?q=${encodeURIComponent(q)}`);
        } catch (_) {
          const [pt, art] = await Promise.all([this.getPartners(), this.getArticles()]);
          const f = q.toLowerCase();
          return {
            partners: pt.partners.filter((p) => (p.name + " " + p.address).toLowerCase().includes(f)).slice(0, 6),
            articles: art.articles.filter((a) => (a.title + " " + a.category).toLowerCase().includes(f)).slice(0, 6),
            pickups: [],
          };
        }
      }
      const db = await initOfflineDB();
      const f = q.toLowerCase();
      const uid = getOfflineSessionUserId();
      return {
        partners: db.partners.filter((p) => (p.name + " " + p.address).toLowerCase().includes(f)).slice(0, 6),
        articles: db.articles.filter((a) => (a.title + " " + a.category).toLowerCase().includes(f)).slice(0, 6),
        pickups: uid ? db.pickups.filter((p) => p.user_id === uid && (p.order_code + " " + p.status).toLowerCase().includes(f)).slice(0, 6) : [],
      };
    },

    // --- COURIER & ADMIN ENDPOINTS ---
    async getCourierPickups() {
      if ((await detectMode()) === "server") return req("GET", "/api/courier/pickups");
      const db = await initOfflineDB();
      return { pickups: db.pickups.map((p) => enrichOfflinePickup(db, p)) };
    },

    async updateCourierStatus(id, payload) {
      if ((await detectMode()) === "server") return req("POST", `/api/courier/pickups/${id}/status`, payload);
      const db = await initOfflineDB();
      const p = db.pickups.find((x) => x.id === Number(id));
      if (!p) throw new Error("Order tidak ditemukan.");
      if (["Selesai", "Dibatalkan", "Ditolak"].includes(p.status)) {
        throw new Error(`Order dengan status '${p.status}' sudah final.`);
      }
      if (payload.status === "Timbang & Verifikasi") {
        let totKg = 0, estPts = 0, totCo2 = 0;
        const map = Object.fromEntries((payload.items || []).map((x) => [Number(x.id), Number(x.actual_kg)]));
        for (const it of p.items) {
          const val = map[it.id] ?? it.estimated_kg;
          if (!Number.isFinite(val) || val < 0 || val > 500) throw new Error("Berat aktual tidak valid.");
          totKg += val;
        }
        if (totKg <= 0) throw new Error("Total berat aktual hasil timbang harus lebih dari 0 Kg.");
        p.items.forEach((it) => {
          it.actual_kg = Number((map[it.id] ?? it.estimated_kg).toFixed(2));
          estPts += Math.round(it.actual_kg * it.points_rate);
          totCo2 += it.actual_kg * it.co2_rate;
        });
        p.actual_weight_kg = Number(totKg.toFixed(2));
        p.estimated_points = estPts;
        p.co2_saved_kg = Number(totCo2.toFixed(2));
        if (payload.courier_photo) p.courier_photo_url = payload.courier_photo;
      }
      p.status = payload.status;
      p.courier_id = getOfflineSessionUserId();
      saveOfflineDB(db);
      return { pickup: enrichOfflinePickup(db, p), message: `Status diperbarui ke ${payload.status}.` };
    },

    async getAdminOverview() {
      if ((await detectMode()) === "server") return req("GET", "/api/admin/overview");
      const db = await initOfflineDB();
      return {
        pickups: db.pickups.map((p) => enrichOfflinePickup(db, p)),
        withdrawals: db.withdrawals.map((w) => {
          const u = db.users.find((x) => x.id === w.user_id);
          return { ...w, user_name: u ? u.nama : "-", username: u ? u.username : "-" };
        }),
        partners: db.partners,
        rates: db.rates,
        articles: db.articles,
      };
    },

    async adminVerifyPickup(id, decision, reason) {
      if ((await detectMode()) === "server") return req("POST", `/api/admin/pickups/${id}/verify`, { decision, reason });
      const db = await initOfflineDB();
      const p = db.pickups.find((x) => x.id === Number(id));
      if (!p) throw new Error("Order tidak ditemukan.");
      if (["Selesai", "Dibatalkan", "Ditolak"].includes(p.status)) {
        throw new Error(`Order dengan status '${p.status}' sudah diproses sebelumnya.`);
      }
      if (decision === "approve") {
        let kg = 0, pts = 0, co2 = 0;
        p.items.forEach((it) => {
          const k = it.actual_kg ?? it.estimated_kg;
          it.actual_kg = k;
          kg += k;
          pts += Math.round(k * it.points_rate);
          co2 += k * it.co2_rate;
        });
        p.status = "Selesai";
        p.actual_weight_kg = Number(kg.toFixed(2));
        p.actual_points = pts;
        p.co2_saved_kg = Number(co2.toFixed(2));
        const owner = db.users.find((u) => u.id === p.user_id);
        if (owner) owner.streak_weeks = (owner.streak_weeks || 1) + 1;
        saveOfflineDB(db);
        return { message: `Setoran disetujui (+${pts.toLocaleString("id-ID")} poin).` };
      }
      p.status = "Ditolak";
      p.cancel_reason = reason || "Ditolak mitra";
      saveOfflineDB(db);
      return { message: "Setoran ditolak." };
    },

    async adminDecideWithdrawal(id, decision, reason) {
      if ((await detectMode()) === "server") return req("POST", `/api/admin/withdrawals/${id}/decision`, { decision, reason });
      const db = await initOfflineDB();
      const w = db.withdrawals.find((x) => x.id === Number(id));
      if (!w || w.status !== "Diproses") throw new Error("Transaksi pencairan tidak dalam status Diproses.");
      w.status = decision === "approve" ? "Berhasil" : "Ditolak";
      w.note = decision === "approve" ? "Disetujui admin" : reason || "Ditolak admin";
      saveOfflineDB(db);
      return { message: `Status pencairan diubah menjadi ${w.status}.` };
    },

    async adminUpdateRate(category, points_per_kg, co2_per_kg) {
      if ((await detectMode()) === "server") return req("PUT", "/api/admin/rates", { category, points_per_kg, co2_per_kg });
      const db = await initOfflineDB();
      const pts = Number(points_per_kg);
      const co2 = Number(co2_per_kg);
      if (!Number.isFinite(pts) || pts < 100 || !Number.isFinite(co2) || co2 <= 0) {
        throw new Error("Tarif poin minimal 100 dan CO2 harus bernilai positif.");
      }
      const r = db.rates.find((x) => x.category === category);
      if (!r) throw new Error(`Kategori '${category}' tidak ditemukan.`);
      r.points_per_kg = Math.round(pts);
      r.co2_per_kg = co2;
      saveOfflineDB(db);
      return { message: `Tarif ${category} diperbarui.` };
    },

    async adminAddPartner(payload) {
      if ((await detectMode()) === "server") return req("POST", "/api/admin/partners", payload);
      const db = await initOfflineDB();
      const openH = Number(payload.open_hour ?? 8);
      const closeH = Number(payload.close_hour ?? 17);
      const cap = Number(payload.daily_capacity_kg ?? 250);
      if (!(openH >= 0 && openH < closeH && closeH <= 24)) throw new Error("Jam buka harus lebih awal dari jam tutup (0–24).");
      if (!(cap > 0)) throw new Error("Kapasitas harian harus lebih dari 0 Kg.");
      const id = db.partners.reduce((m, p) => Math.max(m, p.id), 0) + 1;
      db.partners.push({ id, ...payload, open_hour: openH, close_hour: closeH, daily_capacity_kg: cap, open_days: [1, 2, 3, 4, 5, 6], rating_avg: 5.0, rating_count: 1, is_active: true });
      saveOfflineDB(db);
      return { message: "Mitra ditambahkan." };
    },

    async adminUpdatePartner(id, payload) {
      if ((await detectMode()) === "server") return req("PUT", `/api/admin/partners/${id}`, payload);
      const db = await initOfflineDB();
      const p = db.partners.find((x) => x.id === Number(id));
      if (!p) throw new Error("Mitra tidak ditemukan.");
      const openH = Number(payload.open_hour ?? p.open_hour);
      const closeH = Number(payload.close_hour ?? p.close_hour);
      const cap = Number(payload.daily_capacity_kg ?? p.daily_capacity_kg);
      if (!(openH >= 0 && openH < closeH && closeH <= 24)) throw new Error("Jam buka harus lebih awal dari jam tutup (0–24).");
      if (!(cap > 0)) throw new Error("Kapasitas harian harus lebih dari 0 Kg.");
      Object.assign(p, payload, { open_hour: openH, close_hour: closeH, daily_capacity_kg: cap });
      saveOfflineDB(db);
      return { message: "Mitra diperbarui." };
    },

    async adminCreateArticle(payload) {
      if ((await detectMode()) === "server") return req("POST", "/api/admin/articles", payload);
      const db = await initOfflineDB();
      const rawImg = String(payload.image_url || "").trim();
      if (rawImg && !/^https?:\/\//i.test(rawImg) && !rawImg.startsWith("/uploads/")) {
        throw new Error("URL gambar harus menggunakan protokol http://, https://, atau /uploads/.");
      }
      const id = db.articles.reduce((m, a) => Math.max(m, a.id), 0) + 1;
      const safeParagraphs = String(payload.content || "")
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((s) => `<p>${U.escapeHTML(s)}</p>`)
        .join("\n");
      db.articles.unshift({
        id, slug: payload.title.toLowerCase().replace(/[^a-z0-9]+/g, "-") + "-" + id,
        title: payload.title, category: payload.category, badge_class: "badge-wawasan",
        read_time: "3 Menit Baca", image_url: rawImg || "https://images.unsplash.com/photo-1532996122724-e3c354a0b15b?auto=format&fit=crop&w=1200&q=80",
        video_url: "", excerpt: payload.excerpt || payload.title,
        content_html: safeParagraphs, quiz: [], quiz_points: 0, created_at: new Date().toISOString(),
      });
      saveOfflineDB(db);
      return { message: "Artikel diterbitkan." };
    },

    async adminDeleteArticle(id) {
      if ((await detectMode()) === "server") return req("DELETE", `/api/admin/articles/${id}`);
      const db = await initOfflineDB();
      const before = db.articles.length;
      db.articles = db.articles.filter((a) => a.id !== Number(id));
      if (db.articles.length === before) throw new Error("Artikel tidak ditemukan.");
      saveOfflineDB(db);
      return { message: "Artikel dihapus." };
    },
  };

  global.JemputinAPI = API;
})(window);
