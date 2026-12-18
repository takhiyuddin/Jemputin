/**
 * Jemputin Shared Utilities
 * Keamanan XSS, format tanggal lokal, kompresi gambar, jarak GPS, Toast & Confirm Modal.
 */
(function (global) {
  "use strict";

  function escapeHTML(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // Parsing YYYY-MM-DD ke waktu lokal (mencegah pergeseran 1 hari akibat UTC)
  function parseLocalDate(dateStr) {
    if (!dateStr) return new Date();
    if (/^\d{4}-\d{2}-\d{2}$/.test(dateStr)) {
      const parts = dateStr.split("-").map(Number);
      return new Date(parts[0], parts[1] - 1, parts[2]);
    }
    return new Date(dateStr);
  }

  function toLocalISODate(dateObj) {
    const d = dateObj instanceof Date ? dateObj : new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function formatDateID(dateStr) {
    if (!dateStr) return "-";
    const d = parseLocalDate(dateStr);
    if (isNaN(d.getTime())) return String(dateStr);
    return d.toLocaleDateString("id-ID", {
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  }

  function formatDateTimeID(dateStr) {
    if (!dateStr) return "-";
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return String(dateStr);
    return d.toLocaleDateString("id-ID", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function formatRupiah(num) {
    const val = Math.round(Number(num) || 0);
    return "Rp " + val.toLocaleString("id-ID");
  }

  function formatNumber(num, maxFrac = 1) {
    const val = Number(num) || 0;
    return val.toLocaleString("id-ID", {
      minimumFractionDigits: 0,
      maximumFractionDigits: maxFrac,
    });
  }

  function maskAccountNumber(acc) {
    const clean = String(acc || "").trim();
    if (clean.length <= 4) return clean;
    return "••••" + clean.slice(-4);
  }

  // Rumus Haversine untuk menghitung jarak antar koordinat GPS dalam kilometer
  function haversineKm(lat1, lng1, lat2, lng2) {
    const toRad = (v) => (v * Math.PI) / 180;
    const R = 6371;
    const dLat = toRad(lat2 - lat1);
    const dLng = toRad(lng2 - lng1);
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(toRad(lat1)) *
        Math.cos(toRad(lat2)) *
        Math.sin(dLng / 2) *
        Math.sin(dLng / 2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    return R * c;
  }

  // Status Buka/Tutup dinamis sesuai jam operasional lokal mitra
  function getPartnerOpenState(partner, nowDate) {
    if (!partner || partner.is_active === false || partner.is_active === 0) {
      return { isOpen: false, label: "Nonaktif", detail: "Sedang tidak beroperasi" };
    }
    const now = nowDate instanceof Date ? nowDate : new Date();
    const day = now.getDay(); // 0 = Minggu, 1 = Senin ... 6 = Sabtu
    const hour = now.getHours() + now.getMinutes() / 60;
    const openDays = Array.isArray(partner.open_days)
      ? partner.open_days
      : [1, 2, 3, 4, 5, 6];
    const openH = Number(partner.open_hour ?? 8);
    const closeH = Number(partner.close_hour ?? 17);

    const fmtH = (h) => `${String(Math.floor(h)).padStart(2, "0")}:00`;
    const hoursText = `${fmtH(openH)}–${fmtH(closeH)} WIB`;

    if (!openDays.includes(day)) {
      return { isOpen: false, label: "Tutup Hari Ini", detail: `Jam buka: ${hoursText}` };
    }
    if (hour >= openH && hour < closeH) {
      return { isOpen: true, label: "Buka", detail: hoursText };
    }
    return { isOpen: false, label: "Tutup", detail: `Jam buka: ${hoursText}` };
  }

  // Kompresi gambar di sisi client agar aman dari QuotaExceededError dan hemat bandwidth
  function compressImageToDataURL(file, maxDim = 960, quality = 0.72) {
    return new Promise((resolve, reject) => {
      if (!file) return reject(new Error("File tidak ditemukan."));
      if (!file.type || !file.type.startsWith("image/")) {
        return reject(new Error("File harus berupa gambar (JPG, PNG, atau WebP)."));
      }
      if (file.size > 15 * 1024 * 1024) {
        return reject(new Error("Ukuran file maksimal 15 MB sebelum kompresi."));
      }

      const reader = new FileReader();
      reader.onerror = () => reject(new Error("Gagal membaca file gambar."));
      reader.onload = (ev) => {
        const img = new Image();
        img.onerror = () => reject(new Error("Format gambar tidak dapat diproses."));
        img.onload = () => {
          let w = img.width;
          let h = img.height;
          if (w > maxDim || h > maxDim) {
            if (w >= h) {
              h = Math.round((h * maxDim) / w);
              w = maxDim;
            } else {
              w = Math.round((w * maxDim) / h);
              h = maxDim;
            }
          }
          const canvas = document.createElement("canvas");
          canvas.width = w;
          canvas.height = h;
          const ctx = canvas.getContext("2d");
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(0, 0, w, h);
          ctx.drawImage(img, 0, 0, w, h);
          const dataUrl = canvas.toDataURL("image/jpeg", quality);
          resolve(dataUrl);
        };
        img.src = ev.target.result;
      };
      reader.readAsDataURL(file);
    });
  }

  // SHA-256 fallback untuk mode offline/static (mode server memakai scrypt + salt)
  async function sha256Hex(text) {
    if (global.crypto && global.crypto.subtle) {
      const buf = new TextEncoder().encode(text);
      const hashBuf = await global.crypto.subtle.digest("SHA-256", buf);
      return Array.from(new Uint8Array(hashBuf))
        .map((b) => b.toString(16).padStart(2, "0"))
        .join("");
    }
    // Fallback deterministik jika non-secure context (file:// pada beberapa browser)
    let h1 = 0xdeadbeef,
      h2 = 0x41c6ce57;
    for (let i = 0; i < text.length; i++) {
      const ch = text.charCodeAt(i);
      h1 = Math.imul(h1 ^ ch, 2654435761);
      h2 = Math.imul(h2 ^ ch, 1597334677);
    }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(16).padStart(16, "0");
  }

  // Toast Notification (menggantikan alert() bawaan browser)
  function ensureToastContainer() {
    let el = document.getElementById("jemputinToastContainer");
    if (!el) {
      el = document.createElement("div");
      el.id = "jemputinToastContainer";
      el.className = "jemputin-toast-container";
      el.setAttribute("aria-live", "polite");
      document.body.appendChild(el);
    }
    return el;
  }

  function showToast(message, type = "info", durationMs = 3800) {
    const container = ensureToastContainer();
    const icons = {
      success: "bi-check-circle-fill text-success",
      error: "bi-exclamation-octagon-fill text-danger",
      warning: "bi-exclamation-triangle-fill text-warning",
      info: "bi-info-circle-fill text-info",
    };
    const toast = document.createElement("div");
    toast.className = `jemputin-toast toast-${type}`;
    toast.innerHTML = `
      <i class="bi ${icons[type] || icons.info} fs-5 flex-shrink-0"></i>
      <div class="flex-grow-1">${escapeHTML(message)}</div>
      <button type="button" class="btn-close btn-close-white btn-sm" aria-label="Tutup notifikasi"></button>
    `;
    toast.querySelector(".btn-close").addEventListener("click", () => toast.remove());
    container.appendChild(toast);
    setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, durationMs);
  }

  // Confirm Modal Kustom (menggantikan confirm() bawaan browser)
  function showConfirmModal(title, message, options = {}) {
    return new Promise((resolve) => {
      let modalEl = document.getElementById("jemputinConfirmModal");
      if (!modalEl) {
        modalEl = document.createElement("div");
        modalEl.id = "jemputinConfirmModal";
        modalEl.className = "modal fade";
        modalEl.tabIndex = -1;
        modalEl.innerHTML = `
          <div class="modal-dialog modal-dialog-centered modal-sm">
            <div class="modal-content custom-modal-content p-4 text-center">
              <div class="mb-3" id="jConfirmIconWrap"></div>
              <h5 class="fw-bold mb-2" id="jConfirmTitle"></h5>
              <p class="text-muted small mb-4" id="jConfirmMsg"></p>
              <div class="d-flex gap-2 justify-content-center">
                <button type="button" class="btn-outline-modern flex-fill" id="jConfirmCancel">Batal</button>
                <button type="button" class="btn-black flex-fill" id="jConfirmOk">Ya, Lanjutkan</button>
              </div>
            </div>
          </div>
        `;
        document.body.appendChild(modalEl);
      }
      const isDanger = Boolean(options.danger);
      modalEl.querySelector("#jConfirmIconWrap").innerHTML = isDanger
        ? '<i class="bi bi-exclamation-triangle-fill text-danger fs-1"></i>'
        : '<i class="bi bi-question-circle-fill text-success fs-1"></i>';
      modalEl.querySelector("#jConfirmTitle").textContent = title || "Konfirmasi";
      modalEl.querySelector("#jConfirmMsg").textContent = message || "";
      const okBtn = modalEl.querySelector("#jConfirmOk");
      const cancelBtn = modalEl.querySelector("#jConfirmCancel");
      okBtn.textContent = options.confirmText || "Ya, Lanjutkan";
      cancelBtn.textContent = options.cancelText || "Batal";
      okBtn.style.backgroundColor = isDanger ? "#dc2626" : "";

      const bsModal = bootstrap.Modal.getOrCreateInstance(modalEl);
      let settled = false;
      const done = (val) => {
        if (settled) return;
        settled = true;
        okBtn.onclick = null;
        cancelBtn.onclick = null;
        modalEl.removeEventListener("hidden.bs.modal", onHide);
        bsModal.hide();
        resolve(val);
      };
      const onHide = () => {
        if (!settled) {
          settled = true;
          resolve(false);
        }
      };
      okBtn.onclick = () => done(true);
      cancelBtn.onclick = () => done(false);
      modalEl.addEventListener("hidden.bs.modal", onHide);
      bsModal.show();
    });
  }

  function getStatusMeta(status) {
    const map = {
      "Menunggu Konfirmasi": { badge: "badge-soft-warning", step: 0, icon: "bi-hourglass-split" },
      "Kurir Ditugaskan": { badge: "badge-soft-info", step: 1, icon: "bi-person-badge" },
      "Kurir Menuju Lokasi": { badge: "badge-soft-purple", step: 2, icon: "bi-truck" },
      "Timbang & Verifikasi": { badge: "badge-soft-info", step: 3, icon: "bi-speedometer2" },
      Selesai: { badge: "badge-soft-success", step: 4, icon: "bi-check-circle-fill" },
      Dibatalkan: { badge: "badge-soft-danger", step: -1, icon: "bi-x-circle-fill" },
      Ditolak: { badge: "badge-soft-danger", step: -1, icon: "bi-slash-circle" },
    };
    return map[status] || { badge: "badge-soft-neutral", step: 0, icon: "bi-circle" };
  }

  function getUserTier(totalKg) {
    const kg = Number(totalKg) || 0;
    if (kg >= 100) {
      return { name: "Circular Legend", icon: "bi-award-fill", color: "#7c3aed", nextKg: null, progress: 100 };
    }
    if (kg >= 40) {
      return { name: "Earth Guardian", icon: "bi-globe-asia-australia", color: "#059669", nextKg: 100, progress: Math.min(100, Math.round(((kg - 40) / 60) * 100)) };
    }
    if (kg >= 15) {
      return { name: "Green Hero", icon: "bi-shield-check", color: "#0284c7", nextKg: 40, progress: Math.min(100, Math.round(((kg - 15) / 25) * 100)) };
    }
    return { name: "Eco Starter", icon: "bi-seedling", color: "#d97706", nextKg: 15, progress: Math.min(100, Math.round((kg / 15) * 100)) };
  }

  global.JemputinUtils = {
    escapeHTML,
    parseLocalDate,
    toLocalISODate,
    formatDateID,
    formatDateTimeID,
    formatRupiah,
    formatNumber,
    maskAccountNumber,
    haversineKm,
    getPartnerOpenState,
    compressImageToDataURL,
    sha256Hex,
    showToast,
    showConfirmModal,
    getStatusMeta,
    getUserTier,
  };
})(window);
