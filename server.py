#!/usr/bin/env python3
"""
Jemputin Full-Stack Backend Server (Python 3 Stdlib + SQLite3)
Menjalankan REST API (/api/*), autentikasi scrypt + session cookie,
object storage foto (/uploads/*), dan static file server PWA.

Cara jalankan:
    python3 server.py
Lalu buka: http://localhost:8000
"""

import base64
import datetime
import hashlib
import hmac
import http.cookies
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import sys
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(DATA_DIR, "jemputin.db")
PORT = int(os.environ.get("PORT", "8000"))

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


def iso_now():
    return utc_now().isoformat()


def hash_secret(secret_text: str, salt_hex: str | None = None) -> tuple[str, str]:
    if not salt_hex:
        salt_hex = secrets.token_hex(16)
    dk = hashlib.scrypt(
        secret_text.encode("utf-8"),
        salt=bytes.fromhex(salt_hex),
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    return dk.hex(), salt_hex


def verify_secret(secret_text: str, expected_hash: str, salt_hex: str) -> bool:
    actual_hash, _ = hash_secret(secret_text, salt_hex)
    return hmac.compare_digest(actual_hash, expected_hash)


def mask_account(acc: str) -> str:
    clean = str(acc or "").strip()
    if len(clean) <= 4:
        return clean
    return "••••" + clean[-4:]


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            phone TEXT NOT NULL DEFAULT '',
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            pin_hash TEXT NOT NULL DEFAULT '',
            pin_salt TEXT NOT NULL DEFAULT '',
            role TEXT NOT NULL DEFAULT 'nasabah' CHECK(role IN ('nasabah','kurir','admin')),
            default_address TEXT NOT NULL DEFAULT '',
            saved_addresses_json TEXT NOT NULL DEFAULT '[]',
            saved_accounts_json TEXT NOT NULL DEFAULT '[]',
            referral_code TEXT NOT NULL UNIQUE,
            referred_by TEXT DEFAULT NULL,
            bonus_points INTEGER NOT NULL DEFAULT 0,
            streak_weeks INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            remember_me INTEGER NOT NULL DEFAULT 0,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS password_resets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            otp_code TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            address TEXT NOT NULL,
            district TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            open_hour INTEGER NOT NULL DEFAULT 8,
            close_hour INTEGER NOT NULL DEFAULT 17,
            open_days_json TEXT NOT NULL DEFAULT '[1,2,3,4,5,6]',
            accepted_types_json TEXT NOT NULL DEFAULT '["Plastik","Kardus","Kaca","Logam","Minyak Jelantah","Elektronik"]',
            daily_capacity_kg REAL NOT NULL DEFAULT 250,
            phone TEXT NOT NULL DEFAULT '0274-881234',
            rating_avg REAL NOT NULL DEFAULT 4.8,
            rating_count INTEGER NOT NULL DEFAULT 12,
            is_active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS waste_rates (
            category TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            points_per_kg INTEGER NOT NULL,
            co2_per_kg REAL NOT NULL,
            unit TEXT NOT NULL DEFAULT 'Kg',
            color TEXT NOT NULL DEFAULT '#059669',
            bg_color TEXT NOT NULL DEFAULT '#dcfce7',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS pickups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_code TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL,
            courier_id INTEGER DEFAULT NULL,
            partner_id INTEGER NOT NULL,
            pickup_address TEXT NOT NULL,
            lat REAL DEFAULT NULL,
            lng REAL DEFAULT NULL,
            pickup_date TEXT NOT NULL,
            time_slot TEXT NOT NULL DEFAULT 'Pagi (08:00 - 11:00)',
            status TEXT NOT NULL DEFAULT 'Menunggu Konfirmasi'
                CHECK(status IN (
                    'Menunggu Konfirmasi',
                    'Kurir Ditugaskan',
                    'Kurir Menuju Lokasi',
                    'Timbang & Verifikasi',
                    'Selesai',
                    'Dibatalkan',
                    'Ditolak'
                )),
            estimated_weight_kg REAL NOT NULL DEFAULT 0,
            actual_weight_kg REAL DEFAULT NULL,
            estimated_points INTEGER NOT NULL DEFAULT 0,
            actual_points INTEGER NOT NULL DEFAULT 0,
            co2_saved_kg REAL NOT NULL DEFAULT 0,
            user_photo_url TEXT NOT NULL DEFAULT '',
            courier_photo_url TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            cancel_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(courier_id) REFERENCES users(id) ON DELETE SET NULL,
            FOREIGN KEY(partner_id) REFERENCES partners(id) ON DELETE RESTRICT
        );

        CREATE TABLE IF NOT EXISTS pickup_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pickup_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            estimated_kg REAL NOT NULL,
            actual_kg REAL DEFAULT NULL,
            points_rate INTEGER NOT NULL,
            co2_rate REAL NOT NULL,
            FOREIGN KEY(pickup_id) REFERENCES pickups(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS withdrawals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ref_code TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL,
            method TEXT NOT NULL,
            provider TEXT NOT NULL,
            account_number_masked TEXT NOT NULL,
            account_holder TEXT NOT NULL DEFAULT '',
            amount INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Diproses' CHECK(status IN ('Diproses','Berhasil','Ditolak')),
            gateway TEXT NOT NULL DEFAULT 'Xendit Payouts (Simulasi)',
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            badge_class TEXT NOT NULL DEFAULT 'badge-tips',
            read_time TEXT NOT NULL DEFAULT '4 Menit Baca',
            image_url TEXT NOT NULL DEFAULT '',
            video_url TEXT NOT NULL DEFAULT '',
            excerpt TEXT NOT NULL,
            content_html TEXT NOT NULL,
            quiz_json TEXT NOT NULL DEFAULT '[]',
            quiz_points INTEGER NOT NULL DEFAULT 500,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS quiz_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            article_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            passed INTEGER NOT NULL,
            points_awarded INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, article_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(article_id) REFERENCES articles(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            type TEXT NOT NULL DEFAULT 'info',
            link TEXT NOT NULL DEFAULT 'dashboard.html',
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pickup_id INTEGER NOT NULL UNIQUE,
            user_id INTEGER NOT NULL,
            partner_id INTEGER NOT NULL,
            courier_id INTEGER DEFAULT NULL,
            rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
            comment TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY(pickup_id) REFERENCES pickups(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(partner_id) REFERENCES partners(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS newsletter_subscribers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            created_at TEXT NOT NULL
        );
        """
    )

    seed_data(conn)
    conn.commit()
    conn.close()


def seed_data(conn: sqlite3.Connection):
    cur = conn.cursor()
    now = iso_now()

    # 1. Waste Rates (6 kategori lengkap termasuk Kaca, Logam, Minyak Jelantah)
    if cur.execute("SELECT COUNT(*) FROM waste_rates").fetchone()[0] == 0:
        rates = [
            ("Plastik", "Plastik & Botol PET", 3500, 1.5, "Kg", "#0284c7", "#e0f2fe", now),
            ("Kardus", "Kardus & Kertas", 2000, 0.9, "Kg", "#b45309", "#fef3c7", now),
            ("Kaca", "Botol & Kemasan Kaca", 1500, 0.6, "Kg", "#0f766e", "#ccfbf1", now),
            ("Logam", "Kaleng & Logam Bekas", 5000, 2.8, "Kg", "#475569", "#f1f5f9", now),
            ("Minyak Jelantah", "Minyak Jelantah (UCO)", 6000, 2.5, "Liter", "#ca8a04", "#fef9c3", now),
            ("Elektronik", "E-Waste (Elektronik)", 8500, 3.2, "Kg", "#be123c", "#ffe4e6", now),
        ]
        cur.executemany(
            "INSERT INTO waste_rates (category, label, points_per_kg, co2_per_kg, unit, color, bg_color, updated_at) VALUES (?,?,?,?,?,?,?,?)",
            rates,
        )

    # 2. Partners (9 Bank Sampah Sleman / Yogyakarta dengan jam operasional & kategori nyata)
    if cur.execute("SELECT COUNT(*) FROM partners").fetchone()[0] == 0:
        partners = [
            ("Bank Sampah Condongcatur", "Jl. Ring Road Utara No. 18, Condongcatur, Depok, Sleman", "Depok", -7.7550, 110.3950, 8, 17, "[1,2,3,4,5,6]", '["Plastik","Kardus","Kaca","Logam","Minyak Jelantah","Elektronik"]', 400, "0812-2701-1101", 4.9, 48, 1),
            ("Bank Sampah Maguwo Lestari", "Jl. Tajem Raya, Maguwoharjo, Depok, Sleman", "Depok", -7.7650, 110.4150, 8, 16, "[1,2,3,4,5,6]", '["Plastik","Kardus","Kaca","Logam","Minyak Jelantah"]', 300, "0812-2701-1102", 4.8, 35, 1),
            ("EcoWaste Seturan", "Kawasan Seturan Raya, Caturtunggal, Depok, Sleman", "Depok", -7.7690, 110.4080, 9, 18, "[1,2,3,4,5]", '["Plastik","Kardus","Elektronik","Logam"]', 350, "0812-2701-1103", 4.7, 29, 1),
            ("Bank Sampah Babarsari", "Jl. Babarsari No. 44, Caturtunggal, Depok, Sleman", "Depok", -7.7780, 110.4140, 8, 17, "[1,2,3,4,5,6]", '["Plastik","Kardus","Kaca","Logam","Elektronik"]', 320, "0812-2701-1104", 4.8, 41, 1),
            ("Bank Sampah APEL", "Gempol, Condongcatur, Depok, Sleman", "Depok", -7.7545, 110.4066, 8, 16, "[1,2,3,4,5,6]", '["Plastik","Kardus","Kaca","Minyak Jelantah"]', 250, "0812-2701-1105", 4.9, 52, 1),
            ("Bank Sampah Sawo Kecik", "Wedomartani, Ngemplak, Sleman", "Ngemplak", -7.7455, 110.4135, 8, 15, "[2,4,6]", '["Plastik","Kardus","Logam"]', 200, "0812-2701-1106", 4.6, 19, 1),
            ("Bank Sampah Sumber Rejeki", "Ngabean Wetan, Condongcatur, Depok, Sleman", "Depok", -7.7432, 110.3998, 7, 17, "[1,2,3,4,5,6,0]", '["Plastik","Kardus","Kaca","Logam","Minyak Jelantah"]', 280, "0812-2701-1107", 4.8, 31, 1),
            ("Bank Sampah Ceria", "Perumnas Condongcatur Blok C, Depok, Sleman", "Depok", -7.7573, 110.4068, 8, 17, "[1,2,3,4,5,6]", '["Plastik","Kardus","Kaca","Logam","Elektronik"]', 300, "0812-2701-1108", 4.9, 37, 1),
            ("Bank Sampah Wimalandaru", "Karang Gayam, Caturtunggal, Depok, Sleman", "Depok", -7.7632, 110.3872, 8, 16, "[1,2,3,4,5,6]", '["Plastik","Kardus","Minyak Jelantah","Elektronik"]', 260, "0812-2701-1109", 4.7, 24, 1),
        ]
        cur.executemany(
            """INSERT INTO partners
            (name,address,district,lat,lng,open_hour,close_hour,open_days_json,accepted_types_json,daily_capacity_kg,phone,rating_avg,rating_count,is_active)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            partners,
        )

    # 3. Demo Users (Nasabah, Kurir, Admin + 2 nasabah leaderboard)
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        demo_users = [
            ("Andi Nugraha", "andi", "andi@jemputin.id", "081234567890", "Jemputin123!", "123456", "nasabah",
             "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman",
             json.dumps([
                 {"label": "Rumah Utama", "address": "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman", "lat": -7.7565, "lng": 110.3982},
                 {"label": "Kantor", "address": "Jl. Kaliurang KM 6,5, Depok, Sleman", "lat": -7.7512, "lng": 110.3845}
             ]),
             json.dumps([
                 {"method": "Transfer Bank", "provider": "BCA", "account": "1234567890", "holder": "Andi Nugraha"},
                 {"method": "E-Wallet", "provider": "GoPay", "account": "081234567890", "holder": "Andi Nugraha"}
             ]),
             "JEMPUT-ANDI26", None, 2500, 4),
            ("Raka Pratama (Kurir)", "kurir1", "kurir1@jemputin.id", "081298765432", "Kurir123!", "123456", "kurir",
             "Hub Operasional Condongcatur, Sleman", "[]", "[]", "JEMPUT-KURIR1", None, 0, 1),
            ("Sari Lestari (Admin Mitra)", "admin", "admin@jemputin.id", "081122334455", "Admin123!", "123456", "admin",
             "Kantor Pusat Jemputin Yogyakarta", "[]", "[]", "JEMPUT-ADMIN1", None, 0, 1),
            ("Siti Rahmawati", "siti", "siti@jemputin.id", "081345678901", "Jemputin123!", "123456", "nasabah",
             "Perumnas Condongcatur, Sleman", "[]", "[]", "JEMPUT-SITI26", "JEMPUT-ANDI26", 1500, 6),
            ("Budi Prasetyo", "budi", "budi@jemputin.id", "081456789012", "Jemputin123!", "123456", "nasabah",
             "Jl. Babarsari No. 20, Depok, Sleman", "[]", "[]", "JEMPUT-BUDI26", None, 1000, 3),
        ]
        for u in demo_users:
            pw_hash, salt = hash_secret(u[4])
            pin_hash, pin_salt = hash_secret(u[5])
            cur.execute(
                """INSERT INTO users
                (nama,username,email,phone,password_hash,salt,pin_hash,pin_salt,role,default_address,saved_addresses_json,saved_accounts_json,referral_code,referred_by,bonus_points,streak_weeks,created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (u[0], u[1], u[2], u[3], pw_hash, salt, pin_hash, pin_salt, u[6], u[7], u[8], u[9], u[10], u[11], u[12], u[13], now),
            )

        # Seed realistic pickups & withdrawals for Andi, Siti, Budi
        andi_id = cur.execute("SELECT id FROM users WHERE username='andi'").fetchone()["id"]
        kurir_id = cur.execute("SELECT id FROM users WHERE username='kurir1'").fetchone()["id"]
        siti_id = cur.execute("SELECT id FROM users WHERE username='siti'").fetchone()["id"]
        budi_id = cur.execute("SELECT id FROM users WHERE username='budi'").fetchone()["id"]

        today = datetime.date.today()
        sample_pickups = [
            ("JMP-2026-1001", andi_id, kurir_id, 1, "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman", -7.7565, 110.3982,
             (today - datetime.timedelta(days=5)).isoformat(), "Pagi (08:00 - 11:00)", "Selesai",
             10.5, 11.0, 34500, 36500, 15.9, [("Plastik", 6.0, 6.5, 3500, 1.5), ("Kardus", 4.5, 4.5, 2000, 0.9)]),
            ("JMP-2026-1002", andi_id, kurir_id, 5, "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman", -7.7565, 110.3982,
             (today - datetime.timedelta(days=2)).isoformat(), "Siang (13:00 - 16:00)", "Selesai",
             8.0, 8.2, 53500, 55200, 21.8, [("Elektronik", 4.0, 4.2, 8500, 3.2), ("Minyak Jelantah", 2.0, 2.0, 6000, 2.5), ("Plastik", 2.0, 2.0, 3500, 1.5)]),
            ("JMP-2026-1003", andi_id, kurir_id, 1, "Jl. Anggrek No. 12, Condongcatur, Depok, Sleman", -7.7565, 110.3982,
             (today - datetime.timedelta(days=1)).isoformat(), "Pagi (08:00 - 11:00)", "Timbang & Verifikasi",
             5.5, 5.8, 19750, 0, 9.6, [("Logam", 2.5, 2.8, 5000, 2.8), ("Kaca", 3.0, 3.0, 1500, 0.6)]),
            ("JMP-2026-1004", andi_id, None, 4, "Jl. Kaliurang KM 6,5, Depok, Sleman", -7.7512, 110.3845,
             (today + datetime.timedelta(days=1)).isoformat(), "Siang (13:00 - 16:00)", "Menunggu Konfirmasi",
             4.0, None, 11000, 0, 4.8, [("Plastik", 2.0, None, 3500, 1.5), ("Kardus", 2.0, None, 2000, 0.9)]),
            # Leaderboard data for Siti & Budi
            ("JMP-2026-1005", siti_id, kurir_id, 8, "Perumnas Condongcatur, Sleman", -7.7573, 110.4068,
             (today - datetime.timedelta(days=3)).isoformat(), "Pagi (08:00 - 11:00)", "Selesai",
             24.0, 24.5, 82000, 84500, 37.2, [("Plastik", 14.5, 14.5, 3500, 1.5), ("Kardus", 10.0, 10.0, 2000, 0.9)]),
            ("JMP-2026-1006", budi_id, kurir_id, 4, "Jl. Babarsari No. 20, Depok, Sleman", -7.7780, 110.4140,
             (today - datetime.timedelta(days=4)).isoformat(), "Sore (16:00 - 18:00)", "Selesai",
             14.0, 14.0, 49000, 49000, 22.1, [("Plastik", 8.0, 8.0, 3500, 1.5), ("Logam", 3.0, 3.0, 5000, 2.8), ("Kardus", 3.0, 3.0, 2000, 0.9)]),
        ]
        for sp in sample_pickups:
            cur.execute(
                """INSERT INTO pickups
                (order_code,user_id,courier_id,partner_id,pickup_address,lat,lng,pickup_date,time_slot,status,estimated_weight_kg,actual_weight_kg,estimated_points,actual_points,co2_saved_kg,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (sp[0], sp[1], sp[2], sp[3], sp[4], sp[5], sp[6], sp[7], sp[8], sp[9], sp[10], sp[11], sp[12], sp[13], sp[14], now, now),
            )
            pid = cur.lastrowid
            for it in sp[15]:
                cur.execute(
                    "INSERT INTO pickup_items (pickup_id,category,estimated_kg,actual_kg,points_rate,co2_rate) VALUES (?,?,?,?,?,?)",
                    (pid, it[0], it[1], it[2], it[3], it[4]),
                )

        # Sample withdrawal & notifications for Andi
        cur.execute(
            """INSERT INTO withdrawals
            (ref_code,user_id,method,provider,account_number_masked,account_holder,amount,status,gateway,note,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            ("XND-2026-88412", andi_id, "Transfer Bank", "BCA", "••••7890", "Andi Nugraha", 25000, "Berhasil", "Xendit Payouts (Simulasi)", "Pencairan ke BCA berhasil ditransfer", now, now),
        )
        cur.executemany(
            "INSERT INTO notifications (user_id,title,message,type,link,is_read,created_at) VALUES (?,?,?,?,?,?,?)",
            [
                (andi_id, "Poin Setoran Masuk!", "Setoran JMP-2026-1002 telah diverifikasi mitra. +55.200 poin berhasil ditambahkan.", "success", "dashboard.html", 0, now),
                (andi_id, "Menunggu Persetujuan Mitra", "Kurir telah menimbang ulang order JMP-2026-1003 (5,8 Kg). Menunggu verifikasi akhir admin.", "info", "dashboard.html", 0, now),
                (kurir_id, "Order Baru Tersedia", "Order JMP-2026-1004 di Jl. Kaliurang KM 6,5 menunggu konfirmasi kurir.", "warning", "courier.html", 0, now),
            ],
        )

    # 4. Articles (6 artikel lengkap termasuk 7 kode plastik & kuis Learn & Earn)
    if cur.execute("SELECT COUNT(*) FROM articles").fetchone()[0] == 0:
        articles = [
            (
                "ekonomi-sirkular-era-modern",
                "Mengapa Ekonomi Sirkular Sangat Penting di Era Modern?",
                "Pilihan Editor",
                "badge-editor",
                "5 Menit Baca",
                "https://images.unsplash.com/photo-1532996122724-e3c354a0b15b?auto=format&fit=crop&w=1200&q=80",
                "https://www.youtube.com/embed/OasbYWF4_S8",
                "Ekonomi sirkular adalah model produksi dan konsumsi yang melibatkan berbagi, memperbaiki, dan mendaur ulang material agar limbah mendekati nol.",
                """<p>Selama beberapa dekade terakhir, dunia kita beroperasi pada model ekonomi linier: <strong>Ambil, Buat, Buang</strong>. Kita mengekstraksi sumber daya alam, mengubahnya menjadi produk, dan membuangnya ke tempat pembuangan akhir (TPA) saat rusak. Model ini tidak lagi berkelanjutan.</p>
                <h3>Apa itu Ekonomi Sirkular?</h3>
                <p>Ekonomi sirkular berfokus pada pengurangan limbah hingga ke titik nol dengan melibatkan pembagian, penggunaan kembali, perbaikan, dan daur ulang material yang ada selama mungkin.</p>
                <h3>Tiga Prinsip Utama</h3>
                <ul>
                  <li><strong>Menghilangkan Limbah dan Polusi:</strong> Merancang produk agar tidak menghasilkan limbah beracun atau material sekali buang.</li>
                  <li><strong>Mengedarkan Produk & Material:</strong> Memastikan material tetap berada dalam siklus ekonomi dengan nilai tertinggi.</li>
                  <li><strong>Meregenerasi Alam:</strong> Beralih dari ekstraksi berlebih menuju pemulihan ekosistem alam.</li>
                </ul>
                <p>Melalui platform <strong>Jemputin</strong>, setiap kilogram sampah terpilah yang Anda setorkan kembali menjadi bahan baku industri bernilai guna.</p>""",
                json.dumps([
                    {"q": "Apa perbedaan utama ekonomi sirkular dibanding ekonomi linier?", "options": ["Menambah volume TPA", "Memperpanjang siklus material dan menekan limbah", "Membakar semua sampah plastik"], "answer": 1},
                    {"q": "Berikut ini yang BUKAN prinsip utama ekonomi sirkular adalah...", "options": ["Menghilangkan limbah dan polusi", "Mengedarkan material selama mungkin", "Membuang produk setelah sekali pakai"], "answer": 2},
                    {"q": "Langkah sederhana untuk ikut ekonomi sirkular dari rumah adalah...", "options": ["Memilah sampah anorganik dan menyetorkannya ke bank sampah", "Mencampur sisa makanan dengan baterai bekas", "Membuang kemasan plastik ke sungai"], "answer": 0},
                ]),
                500,
                now,
            ),
            (
                "panduan-pemula-memilah-sampah",
                "Panduan Pemula Memilah Sampah di Rumah Tanpa Ribet",
                "Tips & Trik",
                "badge-tips",
                "4 Menit Baca",
                "https://images.unsplash.com/photo-1604187351574-c75ca79f5807?auto=format&fit=crop&w=1200&q=80",
                "",
                "Langkah pertama menuju bebas sampah dimulai dari dapur. Pelajari cara memisahkan organik, anorganik, dan residu secara efisien.",
                """<p>Langkah paling nyata dan berdampak untuk mulai hidup ramah lingkungan dari rumah adalah <strong>memilah sampah</strong> sejak dari sumbernya.</p>
                <h3>1. Siapkan Tiga Wadah Dasar</h3>
                <ul>
                  <li><strong>Organik:</strong> Sisa makanan, kulit buah, sayuran layu, dan daun kering untuk kompos.</li>
                  <li><strong>Anorganik (Daur Ulang):</strong> Botol plastik, kardus, kertas, kaleng logam, kaca, dan minyak jelantah dalam kondisi bersih dan kering.</li>
                  <li><strong>Residu & B3:</strong> Popok, tisu kotor, styrofoam, serta pisahkan baterai/elektronik rusak (E-Waste) secara khusus.</li>
                </ul>
                <h3>2. Prinsip "Bilas, Keringkan, Pipihkan"</h3>
                <p>Bilas ringan botol minuman atau wadah makanan agar tidak mengundang semut dan bau. Keringkan lalu pipihkan botol atau lipat kardus untuk menghemat ruang penyimpanan sebelum dijemput kurir Jemputin.</p>""",
                json.dumps([
                    {"q": "Mengapa botol plastik bekas minuman perlu dibilas sebelum disetor?", "options": ["Agar lebih berat saat ditimbang", "Mencegah bau, semut, dan kontaminasi proses daur ulang", "Supaya warna botol memudar"], "answer": 1},
                    {"q": "Manakah yang termasuk kategori sampah anorganik daur ulang?", "options": ["Kulit pisang dan sisa nasi", "Kardus kering, botol PET, dan kaleng aluminium", "Tisu bekas dan popok sekali pakai"], "answer": 1},
                    {"q": "Manfaat melipat kardus dan memipihkan botol plastik di rumah adalah...", "options": ["Menghemat ruang simpan dan memudahkan angkut kurir", "Menurunkan nilai poin", "Membuat plastik tidak bisa didaur ulang"], "answer": 0},
                ]),
                500,
                now,
            ),
            (
                "bahaya-tersembunyi-sampah-elektronik",
                "Bahaya Tersembunyi Sampah Elektronik di Laci Anda",
                "E-Waste",
                "badge-ewaste",
                "3 Menit Baca",
                "https://images.unsplash.com/photo-1550009158-9ebf69173e03?auto=format&fit=crop&w=1200&q=80",
                "",
                "Kabel bekas, baterai, dan ponsel rusak mengandung logam berat beracun yang dapat mencemari air tanah jika dibuang sembarangan.",
                """<p>Kabel charger putus, ponsel mati total, baterai bekas, dan lampu LED rusak termasuk kategori <strong>E-Waste (sampah elektronik)</strong>.</p>
                <h3>Mengapa E-Waste Sangat Berbahaya?</h3>
                <p>Perangkat elektronik mengandung logam berat beracun seperti timbal, merkuri, kadmium, dan berilium. Jika berakhir di TPA biasa, zat beracun ini meresap ke dalam tanah dan mencemari air tanah.</p>
                <h3>Cara Penanganan yang Tepat</h3>
                <p>Kumpulkan perangkat elektronik bekas dalam wadah kering terpisah, hapus data pribadi dari ponsel/laptop lama, lalu jadwalkan penjemputan kategori <strong>E-Waste</strong> di Jemputin agar logam mulia (emas, tembaga, perak) dapat diekstraksi secara aman oleh mitra berizin.</p>""",
                json.dumps([
                    {"q": "Zat berbahaya apa yang umum ditemukan pada sampah elektronik?", "options": ["Nitrogen dan humus", "Timbal, merkuri, dan kadmium", "Oksigen murni"], "answer": 1},
                    {"q": "Apa yang sebaiknya dilakukan sebelum menyetorkan ponsel rusak sebagai E-Waste?", "options": ["Membuangnya ke tempat sampah dapur", "Membakarnya di halaman", "Menghapus data pribadi dan memisahkannya dalam wadah kering"], "answer": 2},
                    {"q": "Mengapa E-Waste bernilai ekonomi tinggi saat didaur ulang secara benar?", "options": ["Mengandung logam berharga seperti tembaga, perak, dan emas", "Bisa langsung jadi pupuk kompos", "Terbuat dari kertas daur ulang"], "answer": 0},
                ]),
                500,
                now,
            ),
            (
                "sisa-makanan-menjadi-emas-hitam",
                "Mengubah Sisa Makanan Menjadi 'Emas Hitam' di Rumah",
                "Organik",
                "badge-organik",
                "4 Menit Baca",
                "https://images.unsplash.com/photo-1550989460-0adf9ea622e2?auto=format&fit=crop&w=1200&q=80",
                "",
                "Ikuti panduan praktis menyeimbangkan bahan hijau dan coklat untuk mengubah sampah dapur menjadi pupuk kompos subur.",
                """<p>Lebih dari 50% timbulan sampah rumah tangga di Indonesia adalah sampah organik. Jika membusuk di TPA tanpa oksigen, sampah ini melepaskan gas metana yang memperparah pemanasan global.</p>
                <h3>Resep Sederhana Membuat Kompos</h3>
                <ul>
                  <li><strong>Material Hijau (Kaya Nitrogen):</strong> Sisa sayur, kulit buah, ampas kopi, dan daun segar.</li>
                  <li><strong>Material Coklat (Kaya Karbon):</strong> Daun kering, serbuk gergaji, sobekan kardus polos tanpa plastik.</li>
                </ul>
                <p>Gunakan rasio sekitar 1 bagian hijau banding 2 bagian coklat dalam komposter berlubang aerasi. Aduk tiap minggu agar oksigen tercukupi; dalam 4–6 minggu kompos hitam berbau tanah segar siap digunakan.</p>""",
                json.dumps([
                    {"q": "Gas rumah kaca apa yang dihasilkan saat sampah organik membusuk tanpa oksigen di TPA?", "options": ["Gas Metana (CH4)", "Gas Helium", "Gas Neon"], "answer": 0},
                    {"q": "Contoh material coklat (kaya karbon) dalam pengomposan adalah...", "options": ["Sisa kuah bakso", "Daun kering dan sobekan kardus polos", "Plastik kresek"], "answer": 1},
                    {"q": "Mengapa tumpukan kompos perlu diaduk secara berkala?", "options": ["Menjaga suplai oksigen agar tidak berbau busuk", "Supaya kompos membeku", "Agar menarik lalat"], "answer": 0},
                ]),
                500,
                now,
            ),
            (
                "mengenal-7-kode-jenis-plastik",
                "Mengenal 7 Kode Jenis Plastik dan Artinya",
                "Wawasan",
                "badge-wawasan",
                "6 Menit Baca",
                "https://images.unsplash.com/photo-1595278069441-2cf29f8005a4?auto=format&fit=crop&w=1200&q=80",
                "",
                "Pelajari arti lengkap angka 1 hingga 7 di dalam simbol segitiga plastik agar tahu mana yang aman dipakai ulang dan bernilai tinggi di bank sampah.",
                """<p>Angka 1 sampai 7 di dalam simbol segitiga pada kemasan plastik adalah <strong>Resin Identification Code (RIC)</strong> yang menunjukkan jenis polimer pembuatnya.</p>
                <h3>Daftar Lengkap 7 Kode Jenis Plastik</h3>
                <ul>
                  <li><strong>1 - PET / PETE (Polyethylene Terephthalate):</strong> Botol air mineral dan minuman ringan. Direkomendasikan sekali pakai dan sangat mudah didaur ulang dengan nilai tinggi.</li>
                  <li><strong>2 - HDPE (High-Density Polyethylene):</strong> Botol sampo, deterjen, dan galon/botol susu. Tebal, aman, dan sangat diminati industri daur ulang.</li>
                  <li><strong>3 - PVC (Polyvinyl Chloride):</strong> Pipa air, kabel, dan plastik pembungkus (<em>cling wrap</em>). Sulit didaur ulang dan tidak boleh dibakar karena melepaskan dioksin.</li>
                  <li><strong>4 - LDPE (Low-Density Polyethylene):</strong> Kantong belanja tipis dan bungkus roti. Fleksibel dan dapat didaur ulang pada fasilitas khusus.</li>
                  <li><strong>5 - PP (Polypropylene):</strong> Wadah makanan tahan panas, tutup botol, dan gelas minuman. Aman dipakai ulang dan bernilai baik untuk didaur ulang.</li>
                  <li><strong>6 - PS (Polystyrene):</strong> Styrofoam wadah makanan, sendok plastik rapuh, dan pelindung elektronik. Sangat sulit didaur ulang dan berisiko melepaskan stirena saat terkena panas.</li>
                  <li><strong>7 - Other (Polikarbonat, ABS, Bioplastik/PLA, Multilayer):</strong> Kemasan saset berlapis, galon polikarbonat lama, dan komponen khusus. Umumnya sangat sulit didaur ulang sehingga sebaiknya dikurangi penggunaannya.</li>
                </ul>
                <p>Dengan mengenali ketujuh kode ini, Anda dapat memilih kemasan yang lebih mudah didaur ulang (seperti kode 1, 2, dan 5) serta memisahkan tutup botol (PP) dari badan botol (PET) untuk hasil pilahan terbaik.</p>""",
                json.dumps([
                    {"q": "Kode plastik nomor 6 (PS) umumnya digunakan pada produk apa?", "options": ["Botol air mineral", "Styrofoam dan wadah makanan sekali pakai rapuh", "Pipa air PVC"], "answer": 1},
                    {"q": "Tiga kode plastik yang paling mudah dan bernilai tinggi untuk didaur ulang adalah...", "options": ["1 (PET), 2 (HDPE), dan 5 (PP)", "3 (PVC), 6 (PS), dan 7 (Other)", "Hanya kode 7"], "answer": 0},
                    {"q": "Apa arti simbol kode 7 (Other)?", "options": ["Plastik yang selalu bisa dikomposkan", "Campuran resin lain seperti polikarbonat atau kemasan saset multilayer", "Plastik khusus botol bayi"], "answer": 1},
                ]),
                750,
                now,
            ),
            (
                "dampak-sampah-pada-suhu-bumi",
                "Dampak Nyata Tumpukan Sampah pada Suhu Bumi",
                "Berita",
                "badge-berita",
                "4 Menit Baca",
                "https://images.unsplash.com/photo-1611284446314-60a58ac0deb9?auto=format&fit=crop&w=1200&q=80",
                "",
                "Tumpukan sampah di TPA melepaskan gas metana yang 25–28 kali lebih kuat memerangkap panas dibanding CO2.",
                """<p>Selain asap kendaraan dan pembangkit listrik, gunungan sampah di Tempat Pembuangan Akhir (TPA) merupakan kontributor signifikan terhadap perubahan iklim global.</p>
                <h3>Dari Sampah Menjadi Gas Rumah Kaca</h3>
                <p>Ketika sampah organik tertimbun tanpa oksigen (dekomposisi anaerobik), terbentuk <strong>Gas Metana (CH₄)</strong> yang memiliki daya perangkap panas <strong>25 hingga 28 kali lebih kuat</strong> dibandingkan CO₂ dalam kurun 100 tahun.</p>
                <h3>Bahaya Pembakaran Terbuka</h3>
                <p>Membakar sampah plastik secara terbuka melepaskan karbon hitam (jelaga), dioksin, dan furan yang mempercepat pemanasan atmosfer sekaligus memicu gangguan pernapasan. Memilah dan mendaur ulang melalui ekosistem bank sampah membantu memangkas emisi karbon secara terukur.</p>""",
                json.dumps([
                    {"q": "Seberapa kuat gas metana memerangkap panas dibanding CO2 dalam 100 tahun?", "options": ["2 kali lebih lemah", "25 hingga 28 kali lebih kuat", "Sama persis"], "answer": 1},
                    {"q": "Mengapa membakar sampah plastik di pekarangan sangat berbahaya?", "options": ["Melepaskan karbon hitam dan gas beracun seperti dioksin", "Membuat tanah langsung subur", "Mengurangi emisi karbon"], "answer": 0},
                    {"q": "Dampak langsung mendaur ulang 1 Kg plastik terhadap iklim adalah...", "options": ["Menambah metana", "Mengurangi kebutuhan plastik baru dan mencegah emisi sekitar 1,5 Kg CO2", "Tidak berpengaruh sama sekali"], "answer": 1},
                ]),
                500,
                now,
            ),
        ]
        cur.executemany(
            """INSERT INTO articles
            (slug,title,category,badge_class,read_time,image_url,video_url,excerpt,content_html,quiz_json,quiz_points,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            articles,
        )


def compute_user_summary(conn: sqlite3.Connection, user_id: int) -> dict:
    cur = conn.cursor()
    user = cur.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not user:
        return {}

    done = cur.execute(
        """SELECT COALESCE(SUM(actual_points), 0) AS pts,
                  COALESCE(SUM(COALESCE(actual_weight_kg, estimated_weight_kg)), 0) AS kg,
                  COALESCE(SUM(co2_saved_kg), 0) AS co2,
                  COUNT(*) AS cnt
           FROM pickups WHERE user_id=? AND status='Selesai'""",
        (user_id,),
    ).fetchone()

    pending = cur.execute(
        """SELECT COALESCE(SUM(estimated_points), 0) AS pts, COUNT(*) AS cnt
           FROM pickups WHERE user_id=? AND status IN ('Menunggu Konfirmasi','Kurir Ditugaskan','Kurir Menuju Lokasi','Timbang & Verifikasi')""",
        (user_id,),
    ).fetchone()

    wd = cur.execute(
        """SELECT COALESCE(SUM(amount), 0) AS total
           FROM withdrawals WHERE user_id=? AND status IN ('Diproses','Berhasil')""",
        (user_id,),
    ).fetchone()

    earned_total = int(done["pts"]) + int(user["bonus_points"])
    withdrawn_total = int(wd["total"])
    active_balance = max(0, earned_total - withdrawn_total)

    return {
        "active_balance": active_balance,
        "pending_points": int(pending["pts"]),
        "pending_orders": int(pending["cnt"]),
        "completed_orders": int(done["cnt"]),
        "total_weight_kg": round(float(done["kg"]), 2),
        "total_co2_kg": round(float(done["co2"]), 2),
        "bonus_points": int(user["bonus_points"]),
        "withdrawn_total": withdrawn_total,
        "streak_weeks": int(user["streak_weeks"]),
        "referral_code": user["referral_code"],
    }


def save_base64_image(data_url: str, prefix: str = "img") -> str:
    if not data_url:
        return ""
    if data_url.startswith("/uploads/") or data_url.startswith("http"):
        return data_url
    m = re.match(r"^data:image/(jpeg|jpg|png|webp);base64,(.+)$", data_url, re.IGNORECASE | re.DOTALL)
    if not m:
        raise ValueError("Format foto tidak valid (gunakan JPG, PNG, atau WebP).")
    ext = "jpg" if m.group(1).lower() in ("jpeg", "jpg") else m.group(1).lower()
    raw = base64.b64decode(m.group(2))
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("Ukuran foto terkompresi melebihi batas 2 MB.")
    fname = f"{prefix}_{int(utc_now().timestamp())}_{secrets.token_hex(4)}.{ext}"
    fpath = os.path.join(UPLOAD_DIR, fname)
    with open(fpath, "wb") as f:
        f.write(raw)
    return f"/uploads/{fname}"


def serialize_user(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "nama": row["nama"],
        "username": row["username"],
        "email": row["email"],
        "phone": row["phone"],
        "role": row["role"],
        "default_address": row["default_address"],
        "saved_addresses": json.loads(row["saved_addresses_json"] or "[]"),
        "saved_accounts": json.loads(row["saved_accounts_json"] or "[]"),
        "referral_code": row["referral_code"],
        "bonus_points": row["bonus_points"],
        "streak_weeks": row["streak_weeks"],
        "has_pin": bool(row["pin_hash"]),
        "created_at": row["created_at"],
    }


def serialize_pickup(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    items = [
        dict(r)
        for r in conn.execute(
            "SELECT id, category, estimated_kg, actual_kg, points_rate, co2_rate FROM pickup_items WHERE pickup_id=?",
            (row["id"],),
        ).fetchall()
    ]
    partner = conn.execute("SELECT id, name, address, phone, lat, lng FROM partners WHERE id=?", (row["partner_id"],)).fetchone()
    user = conn.execute("SELECT id, nama, username, phone FROM users WHERE id=?", (row["user_id"],)).fetchone()
    courier = (
        conn.execute("SELECT id, nama, phone FROM users WHERE id=?", (row["courier_id"],)).fetchone()
        if row["courier_id"]
        else None
    )
    review = conn.execute("SELECT rating, comment, created_at FROM reviews WHERE pickup_id=?", (row["id"],)).fetchone()
    return {
        "id": row["id"],
        "order_code": row["order_code"],
        "user_id": row["user_id"],
        "user_name": user["nama"] if user else "-",
        "user_phone": user["phone"] if user else "-",
        "courier_id": row["courier_id"],
        "courier_name": courier["nama"] if courier else None,
        "courier_phone": courier["phone"] if courier else None,
        "partner_id": row["partner_id"],
        "partner_name": partner["name"] if partner else "-",
        "partner_address": partner["address"] if partner else "-",
        "pickup_address": row["pickup_address"],
        "lat": row["lat"],
        "lng": row["lng"],
        "pickup_date": row["pickup_date"],
        "time_slot": row["time_slot"],
        "status": row["status"],
        "estimated_weight_kg": row["estimated_weight_kg"],
        "actual_weight_kg": row["actual_weight_kg"],
        "estimated_points": row["estimated_points"],
        "actual_points": row["actual_points"],
        "co2_saved_kg": row["co2_saved_kg"],
        "user_photo_url": row["user_photo_url"],
        "courier_photo_url": row["courier_photo_url"],
        "notes": row["notes"],
        "cancel_reason": row["cancel_reason"],
        "items": items,
        "review": dict(review) if review else None,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def add_notification(conn: sqlite3.Connection, user_id: int, title: str, message: str, ntype: str = "info", link: str = "dashboard.html"):
    conn.execute(
        "INSERT INTO notifications (user_id,title,message,type,link,is_read,created_at) VALUES (?,?,?,?,?,?,?)",
        (user_id, title, message, ntype, link, 0, iso_now()),
    )


class JemputinHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def log_message(self, format, *args):
        sys.stderr.write(f"[Jemputin] {self.address_string()} - {format % args}\n")

    def end_headers(self):
        parsed_path = urllib.parse.urlparse(getattr(self, "path", "") or "").path
        if not parsed_path.startswith("/api/") and (
            parsed_path in ("", "/")
            or parsed_path.endswith((".html", ".css", ".js", ".json"))
        ):
            self.send_header("Cache-Control", "no-cache, must-revalidate")
        super().end_headers()

    def send_json(self, status: int, payload: dict, extra_headers: list[tuple[str, str]] | None = None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        if length > 8 * 1024 * 1024:
            raise ValueError("Payload terlalu besar.")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def get_session_token(self) -> str | None:
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:].strip()
        cookie_hdr = self.headers.get("Cookie", "")
        if cookie_hdr:
            try:
                c = http.cookies.SimpleCookie()
                c.load(cookie_hdr)
                if "jemputin_session" in c:
                    return c["jemputin_session"].value
            except Exception:
                pass
            m = re.search(r"(?:^|;\s*)jemputin_session=([^;\s]+)", cookie_hdr)
            if m:
                return m.group(1)
        return None

    def get_current_user(self, conn: sqlite3.Connection):
        token = self.get_session_token()
        if not token:
            return None
        row = conn.execute(
            """SELECT u.*, s.expires_at FROM sessions s
               JOIN users u ON u.id = s.user_id
               WHERE s.token = ?""",
            (token,),
        ).fetchone()
        if not row:
            return None
        if row["expires_at"] < iso_now():
            conn.execute("DELETE FROM sessions WHERE token=?", (token,))
            conn.commit()
            return None
        return row

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path.startswith("/api/"):
            self.handle_api_get(path, qs)
            return

        if path.startswith("/uploads/"):
            fname = os.path.basename(path)
            fpath = os.path.join(UPLOAD_DIR, fname)
            if not os.path.isfile(fpath):
                self.send_error(404, "File tidak ditemukan")
                return
            ctype, _ = mimetypes.guess_type(fpath)
            with open(fpath, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.handle_api_write("POST", parsed.path)
            return
        self.send_error(405, "Method Not Allowed")

    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.handle_api_write("PUT", parsed.path)
            return
        self.send_error(405, "Method Not Allowed")

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.handle_api_write("DELETE", parsed.path)
            return
        self.send_error(405, "Method Not Allowed")

    def handle_api_get(self, path: str, qs: dict):
        conn = get_db()
        try:
            if path == "/api/health":
                self.send_json(200, {"ok": True, "mode": "fullstack-sqlite", "time": iso_now()})
                return

            if path == "/api/auth/me":
                u = self.get_current_user(conn)
                if not u:
                    self.send_json(200, {"user": None})
                    return
                self.send_json(200, {"user": serialize_user(u), "summary": compute_user_summary(conn, u["id"])})
                return

            if path == "/api/rates":
                rows = [dict(r) for r in conn.execute("SELECT * FROM waste_rates ORDER BY points_per_kg DESC").fetchall()]
                self.send_json(200, {"rates": rows})
                return

            if path == "/api/partners":
                rows = conn.execute("SELECT * FROM partners ORDER BY name ASC").fetchall()
                partners = []
                for r in rows:
                    d = dict(r)
                    d["open_days"] = json.loads(d.pop("open_days_json") or "[1,2,3,4,5,6]")
                    d["accepted_types"] = json.loads(d.pop("accepted_types_json") or "[]")
                    d["is_active"] = bool(d["is_active"])
                    partners.append(d)
                self.send_json(200, {"partners": partners})
                return

            if path == "/api/articles":
                u = self.get_current_user(conn)
                completed_ids = set()
                if u:
                    completed_ids = {
                        r["article_id"]
                        for r in conn.execute(
                            "SELECT article_id FROM quiz_attempts WHERE user_id=? AND passed=1", (u["id"],)
                        ).fetchall()
                    }
                rows = conn.execute("SELECT * FROM articles ORDER BY id ASC").fetchall()
                arts = []
                for r in rows:
                    d = dict(r)
                    d["quiz"] = json.loads(d.pop("quiz_json") or "[]")
                    d["quiz_completed"] = r["id"] in completed_ids
                    arts.append(d)
                self.send_json(200, {"articles": arts})
                return

            if path == "/api/public-stats":
                total_users = conn.execute("SELECT COUNT(*) FROM users WHERE role='nasabah'").fetchone()[0]
                done = conn.execute(
                    "SELECT COALESCE(SUM(COALESCE(actual_weight_kg, estimated_weight_kg)), 0) AS kg, COALESCE(SUM(co2_saved_kg), 0) AS co2 FROM pickups WHERE status='Selesai'"
                ).fetchone()
                total_partners = conn.execute("SELECT COUNT(*) FROM partners WHERE is_active=1").fetchone()[0]
                self.send_json(
                    200,
                    {
                        "users": total_users,
                        "total_kg": round(float(done["kg"]), 1),
                        "total_co2": round(float(done["co2"]), 1),
                        "partners": total_partners,
                    },
                )
                return

            # Auth-protected GET endpoints
            u = self.get_current_user(conn)
            if not u:
                self.send_json(401, {"error": "Silakan masuk terlebih dahulu."})
                return

            if path == "/api/dashboard":
                summary = compute_user_summary(conn, u["id"])
                pickups = [
                    serialize_pickup(conn, r)
                    for r in conn.execute(
                        "SELECT * FROM pickups WHERE user_id=? ORDER BY created_at DESC", (u["id"],)
                    ).fetchall()
                ]
                withdrawals = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM withdrawals WHERE user_id=? ORDER BY created_at DESC", (u["id"],)
                    ).fetchall()
                ]
                rates = [dict(r) for r in conn.execute("SELECT * FROM waste_rates ORDER BY points_per_kg DESC").fetchall()]

                # Leaderboard top nasabah berdasarkan berat terverifikasi
                lb_rows = conn.execute(
                    """SELECT u.id, u.nama, u.streak_weeks,
                              COALESCE(SUM(CASE WHEN p.status='Selesai' THEN COALESCE(p.actual_weight_kg, p.estimated_weight_kg) ELSE 0 END), 0) AS total_kg,
                              COALESCE(SUM(CASE WHEN p.status='Selesai' THEN p.co2_saved_kg ELSE 0 END), 0) AS total_co2
                       FROM users u
                       LEFT JOIN pickups p ON p.user_id = u.id
                       WHERE u.role = 'nasabah'
                       GROUP BY u.id
                       ORDER BY total_kg DESC, u.streak_weeks DESC
                       LIMIT 10"""
                ).fetchall()
                leaderboard = [
                    {
                        "id": r["id"],
                        "nama": r["nama"],
                        "total_kg": round(float(r["total_kg"]), 1),
                        "total_co2": round(float(r["total_co2"]), 1),
                        "streak_weeks": r["streak_weeks"],
                        "is_me": r["id"] == u["id"],
                    }
                    for r in lb_rows
                ]

                quiz_passed = conn.execute(
                    "SELECT COUNT(*) FROM quiz_attempts WHERE user_id=? AND passed=1", (u["id"],)
                ).fetchone()[0]

                self.send_json(
                    200,
                    {
                        "user": serialize_user(u),
                        "summary": summary,
                        "pickups": pickups,
                        "withdrawals": withdrawals,
                        "rates": rates,
                        "leaderboard": leaderboard,
                        "quiz_passed": quiz_passed,
                    },
                )
                return

            if path == "/api/notifications":
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 30", (u["id"],)
                    ).fetchall()
                ]
                unread = sum(1 for r in rows if not r["is_read"])
                self.send_json(200, {"notifications": rows, "unread_count": unread})
                return

            if path == "/api/search":
                q = (qs.get("q", [""])[0] or "").strip().lower()
                like = f"%{q}%"
                partners = [
                    {"id": r["id"], "name": r["name"], "address": r["address"], "district": r["district"]}
                    for r in conn.execute(
                        "SELECT id, name, address, district FROM partners WHERE lower(name) LIKE ? OR lower(address) LIKE ? LIMIT 6",
                        (like, like),
                    ).fetchall()
                ]
                articles = [
                    {"id": r["id"], "slug": r["slug"], "title": r["title"], "category": r["category"]}
                    for r in conn.execute(
                        "SELECT id, slug, title, category FROM articles WHERE lower(title) LIKE ? OR lower(category) LIKE ? OR lower(excerpt) LIKE ? LIMIT 6",
                        (like, like, like),
                    ).fetchall()
                ]
                pickups = [
                    {"id": r["id"], "order_code": r["order_code"], "status": r["status"], "pickup_date": r["pickup_date"]}
                    for r in conn.execute(
                        "SELECT id, order_code, status, pickup_date FROM pickups WHERE user_id=? AND (lower(order_code) LIKE ? OR lower(status) LIKE ? OR lower(pickup_address) LIKE ?) LIMIT 6",
                        (u["id"], like, like, like),
                    ).fetchall()
                ]
                self.send_json(200, {"partners": partners, "articles": articles, "pickups": pickups})
                return

            if path == "/api/courier/pickups":
                if u["role"] not in ("kurir", "admin"):
                    self.send_json(403, {"error": "Akses khusus kurir atau admin."})
                    return
                rows = conn.execute("SELECT * FROM pickups ORDER BY created_at DESC").fetchall()
                self.send_json(200, {"pickups": [serialize_pickup(conn, r) for r in rows]})
                return

            if path == "/api/admin/overview":
                if u["role"] != "admin":
                    self.send_json(403, {"error": "Akses khusus admin mitra."})
                    return
                pickups = [
                    serialize_pickup(conn, r)
                    for r in conn.execute("SELECT * FROM pickups ORDER BY created_at DESC").fetchall()
                ]
                withdrawals = [
                    dict(r)
                    for r in conn.execute(
                        """SELECT w.*, u.nama AS user_name, u.username
                           FROM withdrawals w JOIN users u ON u.id = w.user_id
                           ORDER BY w.created_at DESC"""
                    ).fetchall()
                ]
                partners = []
                for r in conn.execute("SELECT * FROM partners ORDER BY id ASC").fetchall():
                    d = dict(r)
                    d["open_days"] = json.loads(d.pop("open_days_json") or "[1,2,3,4,5,6]")
                    d["accepted_types"] = json.loads(d.pop("accepted_types_json") or "[]")
                    d["is_active"] = bool(d["is_active"])
                    partners.append(d)
                rates = [dict(r) for r in conn.execute("SELECT * FROM waste_rates ORDER BY points_per_kg DESC").fetchall()]
                articles = [dict(r) for r in conn.execute("SELECT id, slug, title, category, read_time, quiz_points, created_at FROM articles ORDER BY id DESC").fetchall()]
                self.send_json(
                    200,
                    {
                        "pickups": pickups,
                        "withdrawals": withdrawals,
                        "partners": partners,
                        "rates": rates,
                        "articles": articles,
                    },
                )
                return

            self.send_json(404, {"error": "Endpoint tidak ditemukan."})
        except Exception as e:
            self.send_json(500, {"error": f"Kesalahan server: {str(e)}"})
        finally:
            conn.close()

    def handle_api_write(self, method: str, path: str):
        conn = get_db()
        try:
            data = self.read_json_body() if method in ("POST", "PUT") else {}

            # --- PUBLIC AUTH & NEWSLETTER ---
            if method == "POST" and path == "/api/auth/register":
                nama = str(data.get("nama", "")).strip()
                username = str(data.get("username", "")).strip().lower()
                email = str(data.get("email", "")).strip().lower()
                phone = str(data.get("phone", "")).strip()
                password = str(data.get("password", ""))
                pin = str(data.get("pin", "")).strip()
                default_address = str(data.get("default_address", "")).strip()
                ref_input = str(data.get("referral_code", "")).strip().upper()

                if len(nama) < 2:
                    return self.send_json(400, {"error": "Nama lengkap minimal 2 karakter."})
                if not re.match(r"^[a-z0-9_.-]{3,30}$", username):
                    return self.send_json(400, {"error": "Username 3–30 karakter (huruf kecil, angka, titik, atau garis bawah)."})
                if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
                    return self.send_json(400, {"error": "Format alamat email tidak valid."})
                if not re.match(r"^(08|628)[0-9]{8,12}$", phone):
                    return self.send_json(400, {"error": "Nomor WhatsApp harus diawali 08/628 (10–14 digit)."})
                if len(password) < 8:
                    return self.send_json(400, {"error": "Password minimal 8 karakter."})
                if pin and not re.match(r"^[0-9]{6}$", pin):
                    return self.send_json(400, {"error": "PIN pencairan harus 6 digit angka."})

                if conn.execute("SELECT id FROM users WHERE username=? OR email=?", (username, email)).fetchone():
                    return self.send_json(409, {"error": "Username atau email sudah terdaftar."})

                bonus = 0
                referred_by = None
                if ref_input:
                    ref_owner = conn.execute("SELECT id, nama FROM users WHERE referral_code=?", (ref_input,)).fetchone()
                    if ref_owner:
                        referred_by = ref_input
                        bonus = 2000
                        conn.execute("UPDATE users SET bonus_points = bonus_points + 2000 WHERE id=?", (ref_owner["id"],))
                        add_notification(conn, ref_owner["id"], "Bonus Referral Masuk!", f"{nama} mendaftar dengan kode referral Anda (+2.000 poin).", "success", "dashboard.html")

                pw_hash, salt = hash_secret(password)
                pin_hash, pin_salt = hash_secret(pin or "123456")
                my_ref = f"JEMPUT-{username[:5].upper()}{secrets.randbelow(900)+100}"
                saved_addr = json.dumps([{"label": "Alamat Utama", "address": default_address}]) if default_address else "[]"

                cur = conn.execute(
                    """INSERT INTO users
                    (nama,username,email,phone,password_hash,salt,pin_hash,pin_salt,role,default_address,saved_addresses_json,referral_code,referred_by,bonus_points,created_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (nama, username, email, phone, pw_hash, salt, pin_hash, pin_salt, "nasabah", default_address, saved_addr, my_ref, referred_by, bonus, iso_now()),
                )
                uid = cur.lastrowid
                add_notification(
                    conn,
                    uid,
                    "Selamat Datang di Jemputin!",
                    "Akun Anda aktif." + (" Anda mendapat +2.000 poin bonus referral!" if bonus else " Jadwalkan penjemputan pertama Anda."),
                    "success",
                    "pickup.html",
                )
                conn.commit()
                return self.send_json(201, {"message": "Pendaftaran berhasil! Silakan masuk."})

            if method == "POST" and path == "/api/auth/login":
                identifier = str(data.get("username", "")).strip().lower()
                password = str(data.get("password", ""))
                remember = bool(data.get("remember", False))
                user = conn.execute(
                    "SELECT * FROM users WHERE lower(username)=? OR lower(email)=?", (identifier, identifier)
                ).fetchone()
                if not user or not verify_secret(password, user["password_hash"], user["salt"]):
                    return self.send_json(401, {"error": "Username/email atau password salah."})

                token = secrets.token_urlsafe(32)
                days = 30 if remember else 1
                expires = (utc_now() + datetime.timedelta(days=days)).isoformat()
                conn.execute(
                    "INSERT INTO sessions (token,user_id,remember_me,expires_at,created_at) VALUES (?,?,?,?,?)",
                    (token, user["id"], 1 if remember else 0, expires, iso_now()),
                )
                conn.commit()

                max_age = f"; Max-Age={days * 86400}" if remember else ""
                cookie = f"jemputin_session={token}; Path=/; HttpOnly; SameSite=Lax{max_age}"
                return self.send_json(
                    200,
                    {"user": serialize_user(user), "token": token},
                    extra_headers=[("Set-Cookie", cookie)],
                )

            if method == "POST" and path == "/api/auth/logout":
                token = self.get_session_token()
                if token:
                    conn.execute("DELETE FROM sessions WHERE token=?", (token,))
                    conn.commit()
                cookie = "jemputin_session=; Path=/; HttpOnly; Max-Age=0; SameSite=Lax"
                return self.send_json(200, {"message": "Berhasil keluar."}, extra_headers=[("Set-Cookie", cookie)])

            if method == "POST" and path == "/api/auth/forgot-password":
                identifier = str(data.get("identifier", "")).strip().lower()
                user = conn.execute(
                    "SELECT id, email, nama FROM users WHERE lower(username)=? OR lower(email)=?", (identifier, identifier)
                ).fetchone()
                if not user:
                    return self.send_json(404, {"error": "Akun dengan username/email tersebut tidak ditemukan."})
                otp = f"{secrets.randbelow(900000) + 100000}"
                exp = (utc_now() + datetime.timedelta(minutes=15)).isoformat()
                conn.execute(
                    "INSERT INTO password_resets (user_id,otp_code,expires_at,used,created_at) VALUES (?,?,?,0,?)",
                    (user["id"], otp, exp, iso_now()),
                )
                conn.commit()
                # Demo mode mengembalikan OTP untuk kemudahan pengujian lokal (di produksi dikirim via SMTP/WhatsApp)
                return self.send_json(200, {"message": f"Kode OTP reset telah dibuat untuk {user['email']}.", "demo_otp": otp})

            if method == "POST" and path == "/api/auth/reset-password":
                identifier = str(data.get("identifier", "")).strip().lower()
                otp = str(data.get("otp", "")).strip()
                new_password = str(data.get("new_password", ""))
                if len(new_password) < 8:
                    return self.send_json(400, {"error": "Password baru minimal 8 karakter."})
                user = conn.execute(
                    "SELECT id FROM users WHERE lower(username)=? OR lower(email)=?", (identifier, identifier)
                ).fetchone()
                if not user:
                    return self.send_json(404, {"error": "Akun tidak ditemukan."})
                rec = conn.execute(
                    "SELECT * FROM password_resets WHERE user_id=? AND otp_code=? AND used=0 ORDER BY id DESC LIMIT 1",
                    (user["id"], otp),
                ).fetchone()
                if not rec or rec["expires_at"] < iso_now():
                    return self.send_json(400, {"error": "Kode OTP tidak valid atau sudah kedaluwarsa."})
                pw_hash, salt = hash_secret(new_password)
                conn.execute("UPDATE users SET password_hash=?, salt=? WHERE id=?", (pw_hash, salt, user["id"]))
                conn.execute("UPDATE password_resets SET used=1 WHERE id=?", (rec["id"],))
                conn.execute("DELETE FROM sessions WHERE user_id=?", (user["id"],))
                conn.commit()
                return self.send_json(200, {"message": "Password berhasil diperbarui. Silakan masuk kembali."})

            if method == "POST" and path == "/api/newsletter":
                email = str(data.get("email", "")).strip().lower()
                if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
                    return self.send_json(400, {"error": "Masukkan alamat email yang valid."})
                if conn.execute("SELECT id FROM newsletter_subscribers WHERE email=?", (email,)).fetchone():
                    return self.send_json(409, {"error": "Email ini sudah terdaftar pada buletin Jemputin."})
                conn.execute("INSERT INTO newsletter_subscribers (email, created_at) VALUES (?,?)", (email, iso_now()))
                conn.commit()
                return self.send_json(201, {"message": "Berhasil berlangganan buletin mingguan Jemputin!"})

            # --- AUTHENTICATED ENDPOINTS ---
            u = self.get_current_user(conn)
            if not u:
                return self.send_json(401, {"error": "Sesi berakhir. Silakan masuk kembali."})

            # Profile updates
            if method == "PUT" and path == "/api/profile":
                nama = str(data.get("nama", u["nama"])).strip()
                email = str(data.get("email", u["email"])).strip().lower()
                phone = str(data.get("phone", u["phone"])).strip()
                default_address = str(data.get("default_address", u["default_address"])).strip()
                saved_addresses = data.get("saved_addresses")
                saved_accounts = data.get("saved_accounts")

                if len(nama) < 2:
                    return self.send_json(400, {"error": "Nama lengkap minimal 2 karakter."})
                if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
                    return self.send_json(400, {"error": "Format email tidak valid."})
                if phone and not re.match(r"^(08|628)[0-9]{8,12}$", phone):
                    return self.send_json(400, {"error": "Nomor WhatsApp harus diawali 08/628 (10–14 digit)."})
                dup = conn.execute("SELECT id FROM users WHERE email=? AND id<>?", (email, u["id"])).fetchone()
                if dup:
                    return self.send_json(409, {"error": "Email sudah digunakan akun lain."})

                addr_json = json.dumps(saved_addresses) if isinstance(saved_addresses, list) else u["saved_addresses_json"]
                acc_json = json.dumps(saved_accounts) if isinstance(saved_accounts, list) else u["saved_accounts_json"]
                conn.execute(
                    """UPDATE users SET nama=?, email=?, phone=?, default_address=?, saved_addresses_json=?, saved_accounts_json=?
                       WHERE id=?""",
                    (nama, email, phone, default_address, addr_json, acc_json, u["id"]),
                )
                conn.commit()
                updated = conn.execute("SELECT * FROM users WHERE id=?", (u["id"],)).fetchone()
                return self.send_json(200, {"user": serialize_user(updated), "message": "Profil berhasil diperbarui."})

            if method == "POST" and path == "/api/profile/password":
                old_pw = str(data.get("old_password", ""))
                new_pw = str(data.get("new_password", ""))
                if not verify_secret(old_pw, u["password_hash"], u["salt"]):
                    return self.send_json(400, {"error": "Password lama tidak sesuai."})
                if len(new_pw) < 8:
                    return self.send_json(400, {"error": "Password baru minimal 8 karakter."})
                pw_hash, salt = hash_secret(new_pw)
                conn.execute("UPDATE users SET password_hash=?, salt=? WHERE id=?", (pw_hash, salt, u["id"]))
                conn.commit()
                return self.send_json(200, {"message": "Password berhasil diubah."})

            if method == "POST" and path == "/api/profile/pin":
                pw = str(data.get("password", ""))
                new_pin = str(data.get("pin", "")).strip()
                if not verify_secret(pw, u["password_hash"], u["salt"]):
                    return self.send_json(400, {"error": "Password konfirmasi tidak sesuai."})
                if not re.match(r"^[0-9]{6}$", new_pin):
                    return self.send_json(400, {"error": "PIN pencairan harus tepat 6 digit angka."})
                pin_hash, pin_salt = hash_secret(new_pin)
                conn.execute("UPDATE users SET pin_hash=?, pin_salt=? WHERE id=?", (pin_hash, pin_salt, u["id"]))
                conn.commit()
                return self.send_json(200, {"message": "PIN pencairan 6-digit berhasil disimpan."})

            # Notifications read
            if method == "POST" and path == "/api/notifications/read-all":
                conn.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (u["id"],))
                conn.commit()
                return self.send_json(200, {"message": "Semua notifikasi ditandai terbaca."})

            # Create Pickup (Multi-item + compressed photo upload + Pending status)
            if method == "POST" and path == "/api/pickups":
                try:
                    partner_id = int(data.get("partner_id") or 0)
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "ID mitra tidak valid."})
                pickup_address = str(data.get("pickup_address", "")).strip()
                pickup_date = str(data.get("pickup_date", "")).strip()
                time_slot = str(data.get("time_slot", "Pagi (08:00 - 11:00)")).strip()
                lat_raw = data.get("lat")
                lng_raw = data.get("lng")
                try:
                    lat = float(lat_raw) if lat_raw not in (None, "") else None
                    lng = float(lng_raw) if lng_raw not in (None, "") else None
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "Koordinat lokasi tidak valid."})
                notes = str(data.get("notes", "")).strip()
                items = data.get("items") or []
                photo_b64 = str(data.get("photo", ""))

                partner = conn.execute("SELECT * FROM partners WHERE id=? AND is_active=1", (partner_id,)).fetchone()
                if not partner:
                    return self.send_json(400, {"error": "Silakan pilih mitra Bank Sampah yang aktif."})
                if len(pickup_address) < 8:
                    return self.send_json(400, {"error": "Alamat penjemputan minimal 8 karakter dan jelas."})
                if not re.match(r"^\d{4}-\d{2}-\d{2}$", pickup_date):
                    return self.send_json(400, {"error": "Tanggal penjemputan tidak valid."})
                today_str = datetime.date.today().isoformat()
                if pickup_date < today_str:
                    return self.send_json(400, {"error": "Tanggal penjemputan tidak boleh di masa lalu."})
                if not isinstance(items, list) or len(items) == 0:
                    return self.send_json(400, {"error": "Tambahkan minimal satu jenis sampah."})

                rates_map = {r["category"]: dict(r) for r in conn.execute("SELECT * FROM waste_rates").fetchall()}
                total_kg = 0.0
                est_points = 0
                est_co2 = 0.0
                clean_items = []
                for it in items:
                    if not isinstance(it, dict):
                        return self.send_json(400, {"error": "Format item sampah tidak valid."})
                    cat = str(it.get("category", "")).strip()
                    try:
                        kg = float(it.get("estimated_kg") or 0)
                    except (TypeError, ValueError):
                        return self.send_json(400, {"error": f"Berat untuk {cat or 'sampah'} harus berupa angka."})
                    if cat not in rates_map:
                        return self.send_json(400, {"error": f"Kategori sampah '{cat}' tidak dikenal."})
                    if kg <= 0 or kg > 500:
                        return self.send_json(400, {"error": f"Berat untuk {cat} harus antara 0,1 sampai 500."})
                    rate = rates_map[cat]
                    total_kg += kg
                    est_points += round(kg * rate["points_per_kg"])
                    est_co2 += kg * rate["co2_per_kg"]
                    clean_items.append((cat, round(kg, 2), rate["points_per_kg"], rate["co2_per_kg"]))

                if total_kg < 2.0:
                    return self.send_json(400, {"error": "Total berat penjemputan minimal 2 Kg."})
                if not photo_b64:
                    return self.send_json(400, {"error": "Unggah foto bukti sampah di atas timbangan."})

                photo_url = save_base64_image(photo_b64, prefix=f"pickup_u{u['id']}")
                order_code = f"JMP-{datetime.date.today().year}-{secrets.randbelow(90000)+10000}"
                now = iso_now()

                cur = conn.execute(
                    """INSERT INTO pickups
                    (order_code,user_id,partner_id,pickup_address,lat,lng,pickup_date,time_slot,status,
                     estimated_weight_kg,estimated_points,actual_points,co2_saved_kg,user_photo_url,notes,created_at,updated_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (order_code, u["id"], partner_id, pickup_address, lat, lng, pickup_date, time_slot,
                     "Menunggu Konfirmasi", round(total_kg, 2), est_points, 0, round(est_co2, 2), photo_url, notes, now, now),
                )
                pid = cur.lastrowid
                for ci in clean_items:
                    conn.execute(
                        "INSERT INTO pickup_items (pickup_id,category,estimated_kg,points_rate,co2_rate) VALUES (?,?,?,?,?)",
                        (pid, ci[0], ci[1], ci[2], ci[3]),
                    )

                add_notification(
                    conn,
                    u["id"],
                    f"Order {order_code} Dibuat",
                    f"Permintaan jemput {round(total_kg,2)} Kg ke {partner['name']} menunggu konfirmasi kurir. Poin akan masuk setelah verifikasi timbang ulang.",
                    "info",
                    "dashboard.html",
                )
                for k in conn.execute("SELECT id FROM users WHERE role='kurir'").fetchall():
                    add_notification(conn, k["id"], f"Order Baru {order_code}", f"Penjemputan {round(total_kg,2)} Kg di {pickup_address[:60]}", "warning", "courier.html")
                conn.commit()
                created = conn.execute("SELECT * FROM pickups WHERE id=?", (pid,)).fetchone()
                return self.send_json(201, {"pickup": serialize_pickup(conn, created), "message": "Permintaan penjemputan berhasil dijadwalkan!"})

            # Cancel or Reschedule pickup by owner
            m_cancel = re.match(r"^/api/pickups/(\d+)/cancel$", path)
            if method == "POST" and m_cancel:
                pid = int(m_cancel.group(1))
                p = conn.execute("SELECT * FROM pickups WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
                if not p:
                    return self.send_json(404, {"error": "Order tidak ditemukan."})
                if p["status"] not in ("Menunggu Konfirmasi", "Kurir Ditugaskan"):
                    return self.send_json(400, {"error": "Order yang sudah berjalan/selesai tidak dapat dibatalkan."})
                reason = str(data.get("reason", "Dibatalkan oleh nasabah")).strip()
                conn.execute("UPDATE pickups SET status='Dibatalkan', cancel_reason=?, updated_at=? WHERE id=?", (reason, iso_now(), pid))
                add_notification(conn, u["id"], f"Order {p['order_code']} Dibatalkan", reason, "warning", "dashboard.html")
                conn.commit()
                return self.send_json(200, {"message": "Order berhasil dibatalkan."})

            m_resched = re.match(r"^/api/pickups/(\d+)/reschedule$", path)
            if method == "POST" and m_resched:
                pid = int(m_resched.group(1))
                p = conn.execute("SELECT * FROM pickups WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
                if not p:
                    return self.send_json(404, {"error": "Order tidak ditemukan."})
                if p["status"] not in ("Menunggu Konfirmasi", "Kurir Ditugaskan"):
                    return self.send_json(400, {"error": "Jadwal tidak dapat diubah karena kurir sudah menuju lokasi."})
                new_date = str(data.get("pickup_date", "")).strip()
                new_slot = str(data.get("time_slot", p["time_slot"])).strip()
                if not re.match(r"^\d{4}-\d{2}-\d{2}$", new_date) or new_date < datetime.date.today().isoformat():
                    return self.send_json(400, {"error": "Tanggal baru tidak valid atau di masa lalu."})
                conn.execute("UPDATE pickups SET pickup_date=?, time_slot=?, updated_at=? WHERE id=?", (new_date, new_slot, iso_now(), pid))
                add_notification(conn, u["id"], f"Jadwal {p['order_code']} Diubah", f"Dijadwalkan ulang ke {new_date} ({new_slot}).", "info", "dashboard.html")
                conn.commit()
                return self.send_json(200, {"message": "Jadwal penjemputan berhasil diperbarui."})

            # Submit Review for Completed Pickup
            m_rev = re.match(r"^/api/pickups/(\d+)/review$", path)
            if method == "POST" and m_rev:
                pid = int(m_rev.group(1))
                p = conn.execute("SELECT * FROM pickups WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
                if not p or p["status"] != "Selesai":
                    return self.send_json(400, {"error": "Ulasan hanya dapat diberikan untuk order yang sudah Selesai."})
                rating = int(data.get("rating") or 0)
                comment = str(data.get("comment", "")).strip()
                if rating < 1 or rating > 5:
                    return self.send_json(400, {"error": "Rating harus antara 1 sampai 5 bintang."})
                if conn.execute("SELECT id FROM reviews WHERE pickup_id=?", (pid,)).fetchone():
                    return self.send_json(409, {"error": "Anda sudah memberikan ulasan untuk order ini."})
                conn.execute(
                    "INSERT INTO reviews (pickup_id,user_id,partner_id,courier_id,rating,comment,created_at) VALUES (?,?,?,?,?,?,?)",
                    (pid, u["id"], p["partner_id"], p["courier_id"], rating, comment, iso_now()),
                )
                # Update partner average rating
                pr = conn.execute("SELECT rating_avg, rating_count FROM partners WHERE id=?", (p["partner_id"],)).fetchone()
                new_count = pr["rating_count"] + 1
                new_avg = round(((pr["rating_avg"] * pr["rating_count"]) + rating) / new_count, 2)
                conn.execute("UPDATE partners SET rating_avg=?, rating_count=? WHERE id=?", (new_avg, new_count, p["partner_id"]))
                conn.commit()
                return self.send_json(201, {"message": "Terima kasih atas ulasan Anda!"})

            # Courier status updates & actual weigh-in
            m_courier = re.match(r"^/api/courier/pickups/(\d+)/status$", path)
            if method == "POST" and m_courier:
                if u["role"] not in ("kurir", "admin"):
                    return self.send_json(403, {"error": "Akses khusus kurir."})
                pid = int(m_courier.group(1))
                p = conn.execute("SELECT * FROM pickups WHERE id=?", (pid,)).fetchone()
                if not p:
                    return self.send_json(404, {"error": "Order tidak ditemukan."})
                if p["status"] in ("Selesai", "Dibatalkan", "Ditolak"):
                    return self.send_json(400, {"error": f"Order sudah berstatus '{p['status']}' dan tidak dapat diubah."})
                new_status = str(data.get("status", "")).strip()
                allowed = ("Kurir Ditugaskan", "Kurir Menuju Lokasi", "Timbang & Verifikasi")
                if new_status not in allowed:
                    return self.send_json(400, {"error": "Status kurir tidak valid."})

                now = iso_now()
                if new_status == "Timbang & Verifikasi":
                    actual_items = data.get("items") or []
                    if not isinstance(actual_items, list):
                        return self.send_json(400, {"error": "Format daftar item timbangan tidak valid."})
                    actual_map = {}
                    for x in actual_items:
                        if not isinstance(x, dict) or "id" not in x:
                            return self.send_json(400, {"error": "Setiap item timbangan harus memiliki ID dan berat aktual."})
                        try:
                            actual_map[int(x["id"])] = float(x.get("actual_kg", 0))
                        except (TypeError, ValueError):
                            return self.send_json(400, {"error": "Berat aktual harus berupa angka yang valid."})

                    db_items = conn.execute("SELECT * FROM pickup_items WHERE pickup_id=?", (pid,)).fetchall()
                    computed_updates = []
                    total_actual_kg = 0.0
                    total_co2 = 0.0
                    est_actual_pts = 0

                    for di in db_items:
                        akg = actual_map.get(di["id"], float(di["estimated_kg"]))
                        if akg < 0 or akg > 500:
                            return self.send_json(400, {"error": "Berat aktual tiap item harus antara 0 sampai 500 Kg."})
                        computed_updates.append((round(akg, 2), di["id"]))
                        total_actual_kg += akg
                        est_actual_pts += round(akg * di["points_rate"])
                        total_co2 += akg * di["co2_rate"]

                    if total_actual_kg <= 0:
                        return self.send_json(400, {"error": "Total berat aktual hasil timbang harus lebih dari 0 Kg."})

                    courier_photo = str(data.get("courier_photo", ""))
                    photo_url = save_base64_image(courier_photo, prefix=f"courier_p{pid}") if courier_photo else p["courier_photo_url"]

                    for rounded_kg, item_id in computed_updates:
                        conn.execute("UPDATE pickup_items SET actual_kg=? WHERE id=?", (rounded_kg, item_id))

                    conn.execute(
                        """UPDATE pickups SET status=?, courier_id=?, actual_weight_kg=?, estimated_points=?,
                           co2_saved_kg=?, courier_photo_url=?, updated_at=? WHERE id=?""",
                        (new_status, u["id"], round(total_actual_kg, 2), est_actual_pts, round(total_co2, 2), photo_url, now, pid),
                    )
                    add_notification(
                        conn,
                        p["user_id"],
                        f"Timbang Ulang {p['order_code']} Selesai",
                        f"Kurir mencatat berat aktual {round(total_actual_kg,2)} Kg. Menunggu verifikasi akhir dari mitra Bank Sampah.",
                        "info",
                        "dashboard.html",
                    )
                    for adm in conn.execute("SELECT id FROM users WHERE role='admin'").fetchall():
                        add_notification(conn, adm["id"], f"Verifikasi Setoran {p['order_code']}", f"Berat aktual {round(total_actual_kg,2)} Kg siap disetujui.", "warning", "admin.html")
                else:
                    conn.execute(
                        "UPDATE pickups SET status=?, courier_id=?, updated_at=? WHERE id=?",
                        (new_status, u["id"], now, pid),
                    )
                    msg = (
                        f"Kurir {u['nama']} telah menerima tugas penjemputan {p['order_code']}."
                        if new_status == "Kurir Ditugaskan"
                        else f"Kurir {u['nama']} sedang menuju lokasi Anda untuk order {p['order_code']}!"
                    )
                    add_notification(conn, p["user_id"], f"Update {p['order_code']}: {new_status}", msg, "info", "dashboard.html")

                conn.commit()
                updated = conn.execute("SELECT * FROM pickups WHERE id=?", (pid,)).fetchone()
                return self.send_json(200, {"pickup": serialize_pickup(conn, updated), "message": f"Status diperbarui ke {new_status}."})

            # Admin verify/reject pickup (credits points ONLY here!)
            m_adm_p = re.match(r"^/api/admin/pickups/(\d+)/verify$", path)
            if method == "POST" and m_adm_p:
                if u["role"] != "admin":
                    return self.send_json(403, {"error": "Akses khusus admin mitra."})
                pid = int(m_adm_p.group(1))
                p = conn.execute("SELECT * FROM pickups WHERE id=?", (pid,)).fetchone()
                if not p:
                    return self.send_json(404, {"error": "Order tidak ditemukan."})
                if p["status"] in ("Selesai", "Dibatalkan", "Ditolak"):
                    return self.send_json(400, {"error": f"Order sudah berstatus '{p['status']}' dan tidak dapat diverifikasi ulang."})
                decision = str(data.get("decision", "")).strip()
                now = iso_now()

                if decision == "approve":
                    db_items = conn.execute("SELECT * FROM pickup_items WHERE pickup_id=?", (pid,)).fetchall()
                    total_kg = 0.0
                    total_pts = 0
                    total_co2 = 0.0
                    for di in db_items:
                        kg = float(di["actual_kg"] if di["actual_kg"] is not None else di["estimated_kg"])
                        conn.execute("UPDATE pickup_items SET actual_kg=? WHERE id=?", (round(kg, 2), di["id"]))
                        total_kg += kg
                        total_pts += round(kg * di["points_rate"])
                        total_co2 += kg * di["co2_rate"]

                    conn.execute(
                        """UPDATE pickups SET status='Selesai', actual_weight_kg=?, actual_points=?, co2_saved_kg=?, updated_at=?
                           WHERE id=?""",
                        (round(total_kg, 2), total_pts, round(total_co2, 2), now, pid),
                    )
                    conn.execute("UPDATE users SET streak_weeks = streak_weeks + 1 WHERE id=?", (p["user_id"],))
                    add_notification(
                        conn,
                        p["user_id"],
                        f"Poin Order {p['order_code']} Cair!",
                        f"Setoran {round(total_kg,2)} Kg telah disetujui mitra. +{total_pts:,} poin masuk ke saldo aktif Anda.",
                        "success",
                        "dashboard.html",
                    )
                    conn.commit()
                    return self.send_json(200, {"message": f"Setoran disetujui! +{total_pts:,} poin dikreditkan ke nasabah."})
                elif decision == "reject":
                    reason = str(data.get("reason", "Bukti timbangan tidak sesuai")).strip()
                    conn.execute("UPDATE pickups SET status='Ditolak', cancel_reason=?, updated_at=? WHERE id=?", (reason, now, pid))
                    add_notification(conn, p["user_id"], f"Order {p['order_code']} Ditolak", f"Alasan: {reason}", "error", "dashboard.html")
                    conn.commit()
                    return self.send_json(200, {"message": "Setoran ditolak."})
                else:
                    return self.send_json(400, {"error": "Keputusan harus 'approve' atau 'reject'."})

            # Withdrawals (Disbursement + Voucher + Pulsa + Donasi + PIN verification)
            if method == "POST" and path == "/api/withdrawals":
                method_w = str(data.get("method", "")).strip()
                provider = str(data.get("provider", "")).strip()
                account = str(data.get("account", "")).strip()
                holder = str(data.get("holder", u["nama"])).strip()
                pin = str(data.get("pin", "")).strip()
                try:
                    amount = int(data.get("amount") or 0)
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "Nominal harus berupa bilangan bulat."})

                if not u["pin_hash"] or not verify_secret(pin, u["pin_hash"], u["pin_salt"]):
                    return self.send_json(403, {"error": "PIN pencairan 6-digit salah. (PIN demo: 123456)"})

                if method_w not in ("E-Wallet", "Transfer Bank", "Pulsa / Token PLN", "Voucher Belanja", "Donasi Pohon"):
                    return self.send_json(400, {"error": "Metode pencairan tidak didukung."})
                if not provider:
                    return self.send_json(400, {"error": "Silakan pilih penyedia / bank / tujuan pencairan."})

                min_amount = 10000 if method_w in ("Voucher Belanja", "Pulsa / Token PLN", "Donasi Pohon") else 50000
                if amount < min_amount:
                    return self.send_json(400, {"error": f"Minimal penarikan untuk {method_w} adalah {min_amount:,} poin."})

                if method_w == "E-Wallet":
                    if not re.match(r"^(08|628)[0-9]{8,12}$", account):
                        return self.send_json(400, {"error": f"Nomor HP {provider} harus diawali 08/628 (10–14 digit)."})
                    gateway = "Xendit eWallet Disbursement (Simulasi)"
                elif method_w == "Transfer Bank":
                    if not re.match(r"^[0-9]{8,16}$", account):
                        return self.send_json(400, {"error": "Nomor rekening harus 8–16 digit angka."})
                    gateway = "Midtrans Iris Bank Payout (Simulasi)"
                elif method_w == "Pulsa / Token PLN":
                    if not re.match(r"^[0-9]{10,14}$", account):
                        return self.send_json(400, {"error": "Nomor HP / ID Pelanggan PLN harus 10–14 digit angka."})
                    gateway = "Billers Aggregator (Simulasi)"
                else:
                    account = account or u["email"]
                    gateway = "Jemputin Eco-Reward Partner"

                ref_code = f"XND-{datetime.date.today().year}-{secrets.randbelow(900000)+100000}"
                masked = mask_account(account) if method_w not in ("Voucher Belanja", "Donasi Pohon") else account
                init_status = "Berhasil" if method_w in ("Voucher Belanja", "Donasi Pohon") else "Diproses"
                note = (
                    f"Kode voucher/donasi diterbitkan untuk {provider}"
                    if init_status == "Berhasil"
                    else f"Menunggu persetujuan transfer ke {provider} ({masked})"
                )
                now = iso_now()

                conn.execute("BEGIN IMMEDIATE")
                summary = compute_user_summary(conn, u["id"])
                if amount > summary["active_balance"]:
                    conn.rollback()
                    return self.send_json(400, {"error": "Saldo poin aktif tidak mencukupi."})

                cur = conn.execute(
                    """INSERT INTO withdrawals
                    (ref_code,user_id,method,provider,account_number_masked,account_holder,amount,status,gateway,note,created_at,updated_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (ref_code, u["id"], method_w, provider, masked, holder, amount, init_status, gateway, note, now, now),
                )
                wid = cur.lastrowid
                add_notification(
                    conn,
                    u["id"],
                    f"Pencairan {ref_code} ({init_status})",
                    f"{method_w} - {provider} sebesar Rp {amount:,} ({masked}).",
                    "success" if init_status == "Berhasil" else "info",
                    "dashboard.html",
                )
                if init_status == "Diproses":
                    for adm in conn.execute("SELECT id FROM users WHERE role='admin'").fetchall():
                        add_notification(conn, adm["id"], f"Permintaan Pencairan {ref_code}", f"{u['nama']} mengajukan {provider} Rp {amount:,}.", "warning", "admin.html")
                conn.commit()
                created = dict(conn.execute("SELECT * FROM withdrawals WHERE id=?", (wid,)).fetchone())
                return self.send_json(201, {"withdrawal": created, "message": "Permintaan pencairan berhasil dibuat!"})

            # Admin approve/reject withdrawal
            m_adm_w = re.match(r"^/api/admin/withdrawals/(\d+)/decision$", path)
            if method == "POST" and m_adm_w:
                if u["role"] != "admin":
                    return self.send_json(403, {"error": "Akses khusus admin."})
                wid = int(m_adm_w.group(1))
                w = conn.execute("SELECT * FROM withdrawals WHERE id=?", (wid,)).fetchone()
                if not w or w["status"] != "Diproses":
                    return self.send_json(400, {"error": "Transaksi pencairan tidak dalam status Diproses."})
                decision = str(data.get("decision", "")).strip()
                now = iso_now()
                if decision == "approve":
                    conn.execute("UPDATE withdrawals SET status='Berhasil', note='Transfer disetujui & dikirim oleh admin', updated_at=? WHERE id=?", (now, wid))
                    add_notification(conn, w["user_id"], f"Pencairan {w['ref_code']} Berhasil!", f"Dana Rp {w['amount']:,} ke {w['provider']} ({w['account_number_masked']}) telah ditransfer.", "success", "dashboard.html")
                    conn.commit()
                    return self.send_json(200, {"message": "Pencairan disetujui (Berhasil)."})
                elif decision == "reject":
                    reason = str(data.get("reason", "Data rekening tidak cocok")).strip()
                    conn.execute("UPDATE withdrawals SET status='Ditolak', note=?, updated_at=? WHERE id=?", (reason, now, wid))
                    add_notification(conn, w["user_id"], f"Pencairan {w['ref_code']} Ditolak", f"Saldo Rp {w['amount']:,} dikembalikan. Alasan: {reason}", "error", "dashboard.html")
                    conn.commit()
                    return self.send_json(200, {"message": "Pencairan ditolak & saldo dikembalikan otomatis."})
                return self.send_json(400, {"error": "Keputusan tidak valid."})

            # Admin update waste rates
            if method == "PUT" and path == "/api/admin/rates":
                if u["role"] != "admin":
                    return self.send_json(403, {"error": "Akses khusus admin."})
                cat = str(data.get("category", "")).strip()
                try:
                    pts = int(data.get("points_per_kg") or 0)
                    co2 = float(data.get("co2_per_kg") or 0)
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "Tarif poin dan CO2 harus berupa angka yang valid."})
                if pts < 100 or co2 <= 0:
                    return self.send_json(400, {"error": "Tarif poin minimal 100 dan CO2 harus bernilai positif."})
                cur = conn.execute(
                    "UPDATE waste_rates SET points_per_kg=?, co2_per_kg=?, updated_at=? WHERE category=?",
                    (pts, co2, iso_now(), cat),
                )
                if cur.rowcount == 0:
                    return self.send_json(404, {"error": f"Kategori sampah '{cat}' tidak ditemukan."})
                conn.commit()
                return self.send_json(200, {"message": f"Tarif kategori {cat} diperbarui."})

            # Admin add/update partner
            if method == "POST" and path == "/api/admin/partners":
                if u["role"] != "admin":
                    return self.send_json(403, {"error": "Akses khusus admin."})
                name = str(data.get("name", "")).strip()
                address = str(data.get("address", "")).strip()
                district = str(data.get("district", "Depok")).strip()
                try:
                    lat = float(data.get("lat") if data.get("lat") not in (None, "") else -7.758)
                    lng = float(data.get("lng") if data.get("lng") not in (None, "") else 110.402)
                    open_h = int(data.get("open_hour") if data.get("open_hour") not in (None, "") else 8)
                    close_h = int(data.get("close_hour") if data.get("close_hour") not in (None, "") else 17)
                    cap = float(data.get("daily_capacity_kg") if data.get("daily_capacity_kg") not in (None, "") else 250)
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "Koordinat, jam operasional, dan kapasitas mitra harus berupa angka."})
                phone = str(data.get("phone", "0812-0000-0000")).strip()
                accepted = data.get("accepted_types") if isinstance(data.get("accepted_types"), list) and data.get("accepted_types") else ["Plastik", "Kardus", "Kaca", "Logam"]
                if not name or not address:
                    return self.send_json(400, {"error": "Nama dan alamat mitra wajib diisi."})
                if not (0 <= open_h < close_h <= 24):
                    return self.send_json(400, {"error": "Jam operasional harus valid (0 <= jam buka < jam tutup <= 24)."})
                if cap <= 0:
                    return self.send_json(400, {"error": "Kapasitas harian mitra harus lebih dari 0 Kg."})
                conn.execute(
                    """INSERT INTO partners (name,address,district,lat,lng,open_hour,close_hour,accepted_types_json,daily_capacity_kg,phone,is_active)
                       VALUES (?,?,?,?,?,?,?,?,?,?,1)""",
                    (name, address, district, lat, lng, open_h, close_h, json.dumps(accepted), cap, phone),
                )
                conn.commit()
                return self.send_json(201, {"message": f"Mitra {name} berhasil ditambahkan."})

            m_adm_pt = re.match(r"^/api/admin/partners/(\d+)$", path)
            if method == "PUT" and m_adm_pt:
                if u["role"] != "admin":
                    return self.send_json(403, {"error": "Akses khusus admin."})
                pt_id = int(m_adm_pt.group(1))
                existing = conn.execute("SELECT * FROM partners WHERE id=?", (pt_id,)).fetchone()
                if not existing:
                    return self.send_json(404, {"error": "Mitra tidak ditemukan."})
                name = str(data.get("name", existing["name"])).strip() or existing["name"]
                address = str(data.get("address", existing["address"])).strip() or existing["address"]
                district = str(data.get("district", existing["district"])).strip() or existing["district"]
                phone = str(data.get("phone", existing["phone"])).strip() or existing["phone"]
                accepted_json = (
                    json.dumps(data["accepted_types"])
                    if isinstance(data.get("accepted_types"), list) and data["accepted_types"]
                    else existing["accepted_types_json"]
                )
                try:
                    open_h = int(data.get("open_hour") if data.get("open_hour") not in (None, "") else existing["open_hour"])
                    close_h = int(data.get("close_hour") if data.get("close_hour") not in (None, "") else existing["close_hour"])
                    cap = float(data.get("daily_capacity_kg") if data.get("daily_capacity_kg") not in (None, "") else existing["daily_capacity_kg"])
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "Jam operasional dan kapasitas harus berupa angka."})
                if not (0 <= open_h < close_h <= 24):
                    return self.send_json(400, {"error": "Jam operasional harus valid (0 <= jam buka < jam tutup <= 24)."})
                if cap <= 0:
                    return self.send_json(400, {"error": "Kapasitas harian mitra harus lebih dari 0 Kg."})
                is_active = 1 if data.get("is_active", bool(existing["is_active"])) else 0
                conn.execute(
                    """UPDATE partners SET name=?, address=?, district=?, phone=?, accepted_types_json=?,
                       open_hour=?, close_hour=?, daily_capacity_kg=?, is_active=? WHERE id=?""",
                    (name, address, district, phone, accepted_json, open_h, close_h, cap, is_active, pt_id),
                )
                conn.commit()
                return self.send_json(200, {"message": "Data mitra berhasil diperbarui."})

            # Admin CMS Articles
            if method == "POST" and path == "/api/admin/articles":
                if u["role"] != "admin":
                    return self.send_json(403, {"error": "Akses khusus admin."})
                title = str(data.get("title", "")).strip()
                category = str(data.get("category", "Wawasan")).strip()
                excerpt = str(data.get("excerpt", "")).strip()
                body_text = str(data.get("content", "")).strip()
                image_url = str(data.get("image_url", "")).strip() or "https://images.unsplash.com/photo-1532996122724-e3c354a0b15b?auto=format&fit=crop&w=1200&q=80"
                if not (image_url.startswith("http://") or image_url.startswith("https://") or image_url.startswith("/uploads/")):
                    return self.send_json(400, {"error": "URL gambar harus diawali http://, https://, atau /uploads/."})
                if len(title) < 5 or len(body_text) < 20:
                    return self.send_json(400, {"error": "Judul dan isi artikel wajib diisi lengkap."})
                slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") + "-" + secrets.token_hex(2)
                badge_map = {
                    "Pilihan Editor": "badge-editor",
                    "Tips & Trik": "badge-tips",
                    "E-Waste": "badge-ewaste",
                    "Organik": "badge-organik",
                    "Wawasan": "badge-wawasan",
                    "Berita": "badge-berita",
                }
                # Convert paragraphs safely (escape &, <, >)
                paragraphs = [
                    f"<p>{p.strip().replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')}</p>"
                    for p in body_text.split("\n")
                    if p.strip()
                ]
                content_html = "\n".join(paragraphs)
                conn.execute(
                    """INSERT INTO articles (slug,title,category,badge_class,read_time,image_url,excerpt,content_html,quiz_json,quiz_points,created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (slug, title, category, badge_map.get(category, "badge-wawasan"), "3 Menit Baca", image_url, excerpt or title, content_html, "[]", 0, iso_now()),
                )
                conn.commit()
                return self.send_json(201, {"message": "Artikel edukasi berhasil diterbitkan."})

            m_adm_art = re.match(r"^/api/admin/articles/(\d+)$", path)
            if method == "DELETE" and m_adm_art:
                if u["role"] != "admin":
                    return self.send_json(403, {"error": "Akses khusus admin."})
                cur = conn.execute("DELETE FROM articles WHERE id=?", (int(m_adm_art.group(1)),))
                if cur.rowcount == 0:
                    return self.send_json(404, {"error": "Artikel tidak ditemukan."})
                conn.commit()
                return self.send_json(200, {"message": "Artikel dihapus."})

            # Submit Learn & Earn Quiz
            m_quiz = re.match(r"^/api/articles/(\d+)/quiz$", path)
            if method == "POST" and m_quiz:
                aid = int(m_quiz.group(1))
                art = conn.execute("SELECT * FROM articles WHERE id=?", (aid,)).fetchone()
                if not art:
                    return self.send_json(404, {"error": "Artikel tidak ditemukan."})
                quiz = json.loads(art["quiz_json"] or "[]")
                if not quiz:
                    return self.send_json(400, {"error": "Artikel ini tidak memiliki kuis."})
                answers = data.get("answers")
                if not isinstance(answers, list) or len(answers) != len(quiz):
                    return self.send_json(400, {"error": "Jawab seluruh pertanyaan kuis terlebih dahulu."})

                try:
                    score = sum(1 for idx, q in enumerate(quiz) if int(answers[idx]) == int(q["answer"]))
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "Format jawaban kuis tidak valid."})
                passed = 1 if score >= max(1, len(quiz) - 1) else 0
                already = conn.execute("SELECT id, passed FROM quiz_attempts WHERE user_id=? AND article_id=?", (u["id"], aid)).fetchone()
                points_awarded = 0
                if passed and (not already or not already["passed"]):
                    points_awarded = int(art["quiz_points"] or 500)
                    conn.execute("UPDATE users SET bonus_points = bonus_points + ? WHERE id=?", (points_awarded, u["id"]))
                    add_notification(conn, u["id"], "Bonus Kuis Edukasi!", f"Lulus kuis '{art['title']}' ({score}/{len(quiz)}). +{points_awarded} poin masuk saldo!", "success", "dashboard.html")
                if already:
                    if passed and not already["passed"]:
                        conn.execute("UPDATE quiz_attempts SET score=?, passed=1, points_awarded=? WHERE id=?", (score, points_awarded, already["id"]))
                else:
                    conn.execute(
                        "INSERT INTO quiz_attempts (user_id,article_id,score,total,passed,points_awarded,created_at) VALUES (?,?,?,?,?,?,?)",
                        (u["id"], aid, score, len(quiz), passed, points_awarded, iso_now()),
                    )
                conn.commit()
                return self.send_json(
                    200,
                    {
                        "score": score,
                        "total": len(quiz),
                        "passed": bool(passed),
                        "points_awarded": points_awarded,
                        "message": f"Skor Anda {score}/{len(quiz)}." + (f" Selamat! +{points_awarded} poin ditambahkan." if points_awarded else (" Anda sudah pernah mengklaim poin kuis ini." if passed else " Coba lagi agar lulus minimal 2/3!")),
                    },
                )

            return self.send_json(404, {"error": "Endpoint tidak ditemukan."})
        except ValueError as ve:
            if conn.in_transaction:
                conn.rollback()
            self.send_json(400, {"error": str(ve)})
        except Exception as e:
            if conn.in_transaction:
                conn.rollback()
            self.send_json(500, {"error": f"Kesalahan server: {str(e)}"})
        finally:
            conn.close()


def main():
    init_db()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), JemputinHandler)
    print(f"♻️  Jemputin Full-Stack Server berjalan di http://localhost:{PORT}")
    print(f"📦 Database SQLite : {DB_PATH}")
    print(f"🖼️  Object Storage  : {UPLOAD_DIR}")
    print("👤 Akun Demo       : andi / Jemputin123! (Nasabah) | kurir1 / Kurir123! (Kurir) | admin / Admin123! (Admin)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
        server.server_close()


if __name__ == "__main__":
    main()
