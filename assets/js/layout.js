/**
 * Jemputin Shared Layout (Navbar, Global Search, Notification Center, Footer, PWA SW)
 * 100% Pure Light Mode — konsisten di seluruh halaman.
 */
(function (global) {
  "use strict";

  const U = global.JemputinUtils;

  async function initLayout(activeKey) {
    // Register PWA Service Worker jika lewat HTTP/HTTPS
    if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
      navigator.serviceWorker.register("sw.js").catch(() => {});
    }

    const navRoot = document.getElementById("appNavbar");
    const footerRoot = document.getElementById("appFooter");

    let user = null;
    try {
      const me = await global.JemputinAPI.getMe();
      user = me ? me.user : null;
    } catch (_) {
      user = null;
    }

    if (navRoot) {
      const links = [
        { key: "index", href: "index.html", label: "Beranda" },
        { key: "pickup", href: "pickup.html", label: "Jemput" },
        { key: "locations", href: "locations.html", label: "Lokasi" },
        { key: "dashboard", href: "dashboard.html", label: "Dashboard" },
        { key: "edukasi", href: "edukasi.html", label: "Edukasi" },
      ];
      if (user && (user.role === "kurir" || user.role === "admin")) {
        links.push({ key: "courier", href: "courier.html", label: "Panel Kurir" });
      }
      if (user && user.role === "admin") {
        links.push({ key: "admin", href: "admin.html", label: "Panel Admin" });
      }

      const roleBadge = user
        ? user.role === "admin"
          ? '<span class="badge-pill-soft badge-soft-purple ms-1">Admin</span>'
          : user.role === "kurir"
          ? '<span class="badge-pill-soft badge-soft-info ms-1">Kurir</span>'
          : '<span class="badge-pill-soft badge-soft-success ms-1">Nasabah</span>'
        : "";

      const initials = user
        ? user.nama
            .trim()
            .split(/\s+/)
            .slice(0, 2)
            .map((s) => s[0])
            .join("")
            .toUpperCase()
        : "";

      const rightControls = user
        ? `
          <button type="button" class="icon-btn" id="btnOpenGlobalSearch" aria-label="Pencarian Global" title="Cari mitra, artikel, atau order (Ctrl+K)">
            <i class="bi bi-search"></i>
          </button>
          <button type="button" class="icon-btn" id="btnOpenNotifications" aria-label="Notifikasi" title="Pusat Notifikasi">
            <i class="bi bi-bell"></i>
            <span class="notif-dot d-none" id="navNotifCount">0</span>
          </button>
          <div class="dropdown">
            <button type="button" class="avatar-sm" data-bs-toggle="dropdown" aria-expanded="false" aria-label="Menu Akun">
              ${U.escapeHTML(initials || "U")}
            </button>
            <ul class="dropdown-menu dropdown-menu-end mt-2">
              <li class="px-3 py-2">
                <div class="fw-bold" style="color: var(--text-primary);">${U.escapeHTML(user.nama)}</div>
                <div class="small text-muted d-flex align-items-center flex-wrap gap-1 mt-1">
                  <span>@${U.escapeHTML(user.username)}</span>
                  ${roleBadge}
                </div>
              </li>
              <li><hr class="dropdown-divider my-1" /></li>
              <li>
                <a class="dropdown-item" href="profile.html">
                  <i class="bi bi-person-gear me-2 text-success"></i>Profil & Pengaturan
                </a>
              </li>
              <li>
                <a class="dropdown-item" href="dashboard.html">
                  <i class="bi bi-speedometer2 me-2 text-success"></i>Dashboard Saya
                </a>
              </li>
              ${
                user.role === "kurir" || user.role === "admin"
                  ? `<li><a class="dropdown-item" href="courier.html"><i class="bi bi-truck me-2 text-success"></i>Panel Kurir</a></li>`
                  : ""
              }
              ${
                user.role === "admin"
                  ? `<li><a class="dropdown-item" href="admin.html"><i class="bi bi-shield-lock me-2 text-success"></i>Panel Admin Mitra</a></li>`
                  : ""
              }
              <li><hr class="dropdown-divider my-1" /></li>
              <li>
                <button type="button" class="dropdown-item text-danger fw-semibold" id="btnNavLogout">
                  <i class="bi bi-box-arrow-right me-2"></i>Keluar
                </button>
              </li>
            </ul>
          </div>
        `
        : `
          <button type="button" class="icon-btn" id="btnOpenGlobalSearch" aria-label="Pencarian Global" title="Cari mitra atau artikel (Ctrl+K)">
            <i class="bi bi-search"></i>
          </button>
          <a href="login.html" class="btn-outline-modern py-2 px-3">Masuk</a>
          <a href="register.html" class="btn-emerald py-2 px-3 d-none d-sm-inline-flex">Daftar</a>
        `;

      navRoot.innerHTML = `
        <nav class="navbar navbar-custom sticky-top" aria-label="Navigasi Utama">
          <div class="container d-flex justify-content-between align-items-center container-nav-wrapper" style="max-width: 1140px; padding: 0 20px;">
            <a class="navbar-brand" href="index.html">
              <span class="brand-icon-wrap" aria-hidden="true"><i class="bi bi-recycle"></i></span>
              <span>Jemputin</span>
            </a>

            <div class="nav-links-center" id="mobileMenu">
              ${links
                .map(
                  (l) =>
                    `<a href="${l.href}" class="nav-link-custom ${l.key === activeKey ? "active" : ""}">${l.label}</a>`
                )
                .join("")}
            </div>

            <div class="nav-right">
              ${rightControls}
              <button type="button" class="icon-btn menu-toggle-btn" id="btnToggleMobileMenu" aria-label="Buka menu navigasi" aria-expanded="false" aria-controls="mobileMenu">
                <i class="bi bi-list fs-4"></i>
              </button>
            </div>
          </div>
        </nav>
      `;

      const toggleBtn = document.getElementById("btnToggleMobileMenu");
      const mobileMenu = document.getElementById("mobileMenu");
      if (toggleBtn && mobileMenu) {
        toggleBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          const isOpen = mobileMenu.classList.toggle("show-mobile");
          toggleBtn.setAttribute("aria-expanded", String(isOpen));
        });

        document.addEventListener("click", (e) => {
          if (
            mobileMenu.classList.contains("show-mobile") &&
            !mobileMenu.contains(e.target) &&
            !toggleBtn.contains(e.target)
          ) {
            mobileMenu.classList.remove("show-mobile");
            toggleBtn.setAttribute("aria-expanded", "false");
          }
        });
      }

      const logoutBtn = document.getElementById("btnNavLogout");
      if (logoutBtn) {
        logoutBtn.addEventListener("click", async () => {
          const ok = await U.showConfirmModal(
            "Keluar dari Akun?",
            "Anda harus masuk kembali untuk mengakses dashboard dan penjemputan.",
            { confirmText: "Keluar", danger: true }
          );
          if (ok) {
            await global.JemputinAPI.logout();
            U.showToast("Anda berhasil keluar.", "info");
            setTimeout(() => {
              window.location.href = "login.html";
            }, 350);
          }
        });
      }

      injectGlobalOverlays(user);
      if (user) {
        refreshNotifications();
      }
    }

    if (footerRoot) {
      const modeLabel =
        global.JemputinAPI.getMode() === "server"
          ? "Mode Full-Stack (SQLite API)"
          : "Mode Offline (Penyimpanan Terisolasi per Akun)";
      footerRoot.innerHTML = `
        <footer class="border-top mt-5 py-4 text-muted" style="font-size: 0.85rem; background: #ffffff; border-color: var(--border-color) !important;">
          <div class="container d-flex flex-column flex-md-row justify-content-between align-items-center gap-3" style="max-width: 1140px; padding: 0 20px;">
            <div class="d-flex align-items-center gap-2">
              <i class="bi bi-recycle text-success"></i>
              <strong style="color: var(--text-primary);">Jemputin</strong>
              <span>&copy; 2026 — Ekonomi Sirkular & Pengelolaan Sampah.</span>
            </div>
            <div class="d-flex align-items-center flex-wrap justify-content-center gap-3 small">
              <span class="badge-pill-soft badge-soft-neutral">${U.escapeHTML(modeLabel)}</span>
              <a href="locations.html" class="footer-link">Lokasi</a>
              <a href="edukasi.html" class="footer-link">Edukasi</a>
              <a href="dashboard.html#kalkulator-emisi" class="footer-link">Kalkulator</a>
            </div>
          </div>
        </footer>
      `;
    }

    return user;
  }

  function injectGlobalOverlays(user) {
    if (!document.getElementById("modalGlobalSearch")) {
      const searchModal = document.createElement("div");
      searchModal.id = "modalGlobalSearch";
      searchModal.className = "modal fade";
      searchModal.tabIndex = -1;
      searchModal.innerHTML = `
        <div class="modal-dialog modal-dialog-centered modal-lg">
          <div class="modal-content custom-modal-content p-4">
            <div class="d-flex align-items-center justify-content-between mb-3">
              <h5 class="fw-bold mb-0"><i class="bi bi-search me-2 text-success"></i>Pencarian Global</h5>
              <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Tutup"></button>
            </div>
            <input type="search" id="globalSearchInput" class="form-control-modern mb-3" placeholder="Cari mitra Bank Sampah, artikel edukasi, atau kode order..." autocomplete="off" />
            <div id="globalSearchResults" style="max-height: 360px; overflow-y: auto;">
              <p class="text-muted small text-center py-4 mb-0">Ketik kata kunci (misal: <strong>Condongcatur</strong>, <strong>Plastik</strong>, atau <strong>JMP</strong>)...</p>
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(searchModal);

      const input = searchModal.querySelector("#globalSearchInput");
      let timer = null;
      input.addEventListener("input", () => {
        clearTimeout(timer);
        timer = setTimeout(() => runGlobalSearch(input.value), 200);
      });
      searchModal.addEventListener("shown.bs.modal", () => input.focus());

      // Shortcut keyboard Cmd+K / Ctrl+K untuk pencarian global
      document.addEventListener("keydown", (e) => {
        if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
          e.preventDefault();
          bootstrap.Modal.getOrCreateInstance(searchModal).show();
        }
      });
    }

    const btnSearch = document.getElementById("btnOpenGlobalSearch");
    if (btnSearch) {
      btnSearch.addEventListener("click", () => {
        bootstrap.Modal.getOrCreateInstance(document.getElementById("modalGlobalSearch")).show();
      });
    }

    if (user && !document.getElementById("offcanvasNotifications")) {
      const notifCanvas = document.createElement("div");
      notifCanvas.id = "offcanvasNotifications";
      notifCanvas.className = "offcanvas offcanvas-end";
      notifCanvas.tabIndex = -1;
      notifCanvas.innerHTML = `
        <div class="offcanvas-header border-bottom">
          <h5 class="offcanvas-title fw-bold"><i class="bi bi-bell me-2 text-success"></i>Notifikasi</h5>
          <div class="d-flex align-items-center gap-2">
            <button type="button" class="btn-link-emerald" id="btnMarkAllRead">Tandai dibaca</button>
            <button type="button" class="btn-close" data-bs-dismiss="offcanvas" aria-label="Tutup"></button>
          </div>
        </div>
        <div class="offcanvas-body p-3" id="notifListContainer">
          <div class="text-center text-muted py-5 small">Memuat notifikasi...</div>
        </div>
      `;
      document.body.appendChild(notifCanvas);

      notifCanvas.querySelector("#btnMarkAllRead").addEventListener("click", async () => {
        try {
          await global.JemputinAPI.markNotificationsRead();
          refreshNotifications();
          U.showToast("Semua notifikasi ditandai sudah dibaca.", "success");
        } catch (err) {
          U.showToast(err.message, "error");
        }
      });
    }

    const btnNotif = document.getElementById("btnOpenNotifications");
    if (btnNotif) {
      btnNotif.addEventListener("click", () => {
        refreshNotifications();
        bootstrap.Offcanvas.getOrCreateInstance(document.getElementById("offcanvasNotifications")).show();
      });
    }
  }

  async function runGlobalSearch(q) {
    const box = document.getElementById("globalSearchResults");
    if (!box) return;
    const term = (q || "").trim();
    if (!term) {
      box.innerHTML = `<p class="text-muted small text-center py-4 mb-0">Ketik kata kunci untuk mulai mencari...</p>`;
      return;
    }
    try {
      const res = await global.JemputinAPI.globalSearch(term);
      let html = "";
      if (res.partners && res.partners.length) {
        html += `<div class="small fw-bold text-muted text-uppercase mb-2 mt-1">Mitra Bank Sampah</div>`;
        html += res.partners
          .map(
            (p) => `
          <a href="locations.html?q=${encodeURIComponent(p.name)}" class="search-result-item">
            <div>
              <div class="fw-semibold">${U.escapeHTML(p.name)}</div>
              <div class="small text-muted">${U.escapeHTML(p.address)}</div>
            </div>
            <i class="bi bi-geo-alt text-success fs-5"></i>
          </a>`
          )
          .join("");
      }
      if (res.articles && res.articles.length) {
        html += `<div class="small fw-bold text-muted text-uppercase mb-2 mt-3">Artikel Edukasi</div>`;
        html += res.articles
          .map(
            (a) => `
          <a href="edukasi.html#artikel/${encodeURIComponent(a.slug)}" class="search-result-item">
            <div>
              <div class="fw-semibold">${U.escapeHTML(a.title)}</div>
              <div class="small text-muted">${U.escapeHTML(a.category)}</div>
            </div>
            <i class="bi bi-book text-success fs-5"></i>
          </a>`
          )
          .join("");
      }
      if (res.pickups && res.pickups.length) {
        html += `<div class="small fw-bold text-muted text-uppercase mb-2 mt-3">Riwayat Penjemputan Anda</div>`;
        html += res.pickups
          .map(
            (p) => `
          <a href="dashboard.html" class="search-result-item">
            <div>
              <div class="fw-semibold">${U.escapeHTML(p.order_code)}</div>
              <div class="small text-muted">${U.formatDateID(p.pickup_date)}</div>
            </div>
            <span class="badge-pill-soft ${U.getStatusMeta(p.status).badge}">${U.escapeHTML(p.status)}</span>
          </a>`
          )
          .join("");
      }
      if (!html) {
        html = `<div class="text-center text-muted py-4 small"><i class="bi bi-search fs-3 d-block mb-2 opacity-50"></i>Tidak ada hasil untuk "${U.escapeHTML(term)}".</div>`;
      }
      box.innerHTML = html;
    } catch (e) {
      box.innerHTML = `<div class="text-danger small text-center py-3">${U.escapeHTML(e.message)}</div>`;
    }
  }

  async function refreshNotifications() {
    const dot = document.getElementById("navNotifCount");
    const box = document.getElementById("notifListContainer");
    try {
      const data = await global.JemputinAPI.getNotifications();
      const count = data.unread_count || 0;
      if (dot) {
        if (count > 0) {
          dot.textContent = count > 9 ? "9+" : String(count);
          dot.classList.remove("d-none");
        } else {
          dot.classList.add("d-none");
        }
      }
      if (box) {
        if (!data.notifications || !data.notifications.length) {
          box.innerHTML = `<div class="text-center text-muted py-5 small"><i class="bi bi-bell-slash fs-2 d-block mb-2 opacity-50"></i>Belum ada notifikasi.</div>`;
        } else {
          box.innerHTML = data.notifications
            .map(
              (n) => `
            <a href="${U.escapeHTML(n.link || "dashboard.html")}" class="notif-item ${n.is_read ? "" : "unread"}">
              <div class="d-flex justify-content-between align-items-start gap-2 mb-1">
                <strong class="small">${U.escapeHTML(n.title)}</strong>
                ${n.is_read ? "" : '<span class="badge-pill-soft badge-soft-success" style="font-size:0.68rem;">Baru</span>'}
              </div>
              <div class="small text-muted mb-1">${U.escapeHTML(n.message)}</div>
              <div class="text-muted" style="font-size:0.72rem;">${U.formatDateTimeID(n.created_at)}</div>
            </a>`
            )
            .join("");
        }
      }
    } catch (_) {}
  }

  global.JemputinLayout = {
    initLayout,
    refreshNotifications,
  };
})(window);
