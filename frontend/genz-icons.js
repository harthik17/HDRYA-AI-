/* HṚDAYA AI — Gen-Z 3D Glossy Squircle Icon Set (no radium colours) */
(function () {
  const ICONS = {
    overview: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-ov-a" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#818cf8"/><stop offset="100%" stop-color="#4f46e5"/></linearGradient>
          <linearGradient id="gz-ov-b" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#60a5fa"/><stop offset="100%" stop-color="#2563eb"/></linearGradient>
          <linearGradient id="gz-ov-c" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#f472b6"/><stop offset="100%" stop-color="#7c3aed"/></linearGradient>
        </defs>
        <rect x="8" y="8" width="14" height="14" rx="5" fill="url(#gz-ov-a)"/>
        <rect x="26" y="8" width="14" height="14" rx="5" fill="url(#gz-ov-b)"/>
        <rect x="8" y="26" width="14" height="14" rx="5" fill="url(#gz-ov-c)"/>
        <rect x="26" y="26" width="14" height="14" rx="5" fill="#e2e8f0"/>
        <rect x="10" y="10" width="6" height="3" rx="1.5" fill="rgba(255,255,255,0.45)"/>
        <rect x="28" y="10" width="6" height="3" rx="1.5" fill="rgba(255,255,255,0.45)"/>
      </svg>`,

    assistant: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-bot-body" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#e0e7ff"/><stop offset="100%" stop-color="#a5b4fc"/></linearGradient>
          <linearGradient id="gz-bot-visor" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#1e1b4b"/><stop offset="100%" stop-color="#312e81"/></linearGradient>
          <linearGradient id="gz-bot-ant" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#60a5fa"/><stop offset="100%" stop-color="#7c3aed"/></linearGradient>
        </defs>
        <rect x="22" y="6" width="4" height="7" rx="2" fill="#94a3b8"/>
        <circle cx="24" cy="6" r="3.5" fill="url(#gz-bot-ant)"/>
        <rect x="9" y="13" width="30" height="25" rx="10" fill="url(#gz-bot-body)"/>
        <rect x="13" y="19" width="22" height="12" rx="6" fill="url(#gz-bot-visor)"/>
        <circle cx="19.5" cy="25" r="2.6" fill="#60a5fa"/>
        <circle cx="28.5" cy="25" r="2.6" fill="#a78bfa"/>
        <path d="M21 34.5c1.8 1.4 4.2 1.4 6 0" stroke="#4f46e5" stroke-width="2.2" stroke-linecap="round"/>
      </svg>`,

    planner: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-cal-card" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#dbeafe"/></linearGradient>
          <linearGradient id="gz-cal-head" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fb7185"/><stop offset="100%" stop-color="#6366f1"/></linearGradient>
        </defs>
        <rect x="8" y="11" width="32" height="29" rx="8" fill="url(#gz-cal-card)"/>
        <path d="M8 19c0-4.4 3.6-8 8-8h16c4.4 0 8 3.6 8 8v2H8v-2z" fill="url(#gz-cal-head)"/>
        <rect x="15" y="7" width="4" height="7" rx="2" fill="#e2e8f0"/>
        <rect x="29" y="7" width="4" height="7" rx="2" fill="#e2e8f0"/>
        <rect x="14" y="25" width="6" height="5" rx="2" fill="#6366f1"/>
        <rect x="22" y="25" width="6" height="5" rx="2" fill="#93c5fd"/>
        <rect x="30" y="25" width="4" height="5" rx="2" fill="#cbd5e1"/>
        <rect x="14" y="32" width="12" height="4" rx="2" fill="#cbd5e1"/>
      </svg>`,

    notes: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-note-doc" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#e0e7ff"/></linearGradient>
          <linearGradient id="gz-note-pen" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fb923c"/><stop offset="100%" stop-color="#f43f5e"/></linearGradient>
        </defs>
        <path d="M11 10a4 4 0 0 1 4-4h12l9 9v23a4 4 0 0 1-4 4H15a4 4 0 0 1-4-4V10z" fill="url(#gz-note-doc)"/>
        <path d="M27 6v6a3 3 0 0 0 3 3h6l-9-9z" fill="#c7d2fe"/>
        <rect x="15" y="19" width="14" height="2.6" rx="1.3" fill="#94a3b8"/>
        <rect x="15" y="24" width="11" height="2.6" rx="1.3" fill="#94a3b8"/>
        <rect x="15" y="29" width="8" height="2.6" rx="1.3" fill="#94a3b8"/>
        <g transform="rotate(42 32 30)">
          <rect x="28" y="18" width="7" height="19" rx="2.5" fill="url(#gz-note-pen)"/>
          <rect x="28" y="18" width="7" height="4.5" rx="2" fill="#fb7185"/>
          <polygon points="28,37 35,37 31.5,42" fill="#fde68a"/>
        </g>
      </svg>`,

    timer: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-tm-ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#60a5fa"/><stop offset="100%" stop-color="#6366f1"/></linearGradient>
          <linearGradient id="gz-tm-face" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#f8fafc"/><stop offset="100%" stop-color="#dbeafe"/></linearGradient>
        </defs>
        <rect x="19" y="5" width="10" height="4" rx="2" fill="#818cf8"/>
        <circle cx="24" cy="26" r="15.5" fill="url(#gz-tm-ring)"/>
        <circle cx="24" cy="26" r="11.5" fill="url(#gz-tm-face)"/>
        <path d="M24 19v7.5l5 3" stroke="#4f46e5" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="24" cy="26.5" r="2.2" fill="#fb7185"/>
      </svg>`,

    resources: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-fol-back" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#4f46e5"/><stop offset="100%" stop-color="#3b82f6"/></linearGradient>
          <linearGradient id="gz-fol-front" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#93c5fd"/><stop offset="100%" stop-color="#6366f1"/></linearGradient>
        </defs>
        <path d="M7 14a4 4 0 0 1 4-4h9l3.5 4H37a4 4 0 0 1 4 4v17a4 4 0 0 1-4 4H11a4 4 0 0 1-4-4V14z" fill="url(#gz-fol-back)"/>
        <rect x="13" y="14" width="22" height="10" rx="3" fill="#ffffff" opacity="0.9"/>
        <rect x="7" y="19" width="34" height="20" rx="5" fill="url(#gz-fol-front)"/>
        <rect x="12" y="23" width="12" height="2.6" rx="1.3" fill="rgba(255,255,255,0.55)"/>
      </svg>`,

    career: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-car-cap" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#a78bfa"/><stop offset="100%" stop-color="#4f46e5"/></linearGradient>
          <linearGradient id="gz-car-base" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#60a5fa"/><stop offset="100%" stop-color="#3730a3"/></linearGradient>
        </defs>
        <path d="M13 24v8c0 3.5 5 6.5 11 6.5s11-3 11-6.5v-8l-11 5-11-5z" fill="url(#gz-car-base)"/>
        <path d="M24 10L6 18.5 24 27l18-8.5L24 10z" fill="url(#gz-car-cap)"/>
        <path d="M38 20v11" stroke="#fbbf24" stroke-width="2.6" stroke-linecap="round"/>
        <circle cx="38" cy="32.5" r="2.6" fill="#fbbf24"/>
      </svg>`,

    subjects: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-sub-1" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#818cf8"/><stop offset="100%" stop-color="#4f46e5"/></linearGradient>
          <linearGradient id="gz-sub-2" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#60a5fa"/><stop offset="100%" stop-color="#2563eb"/></linearGradient>
          <linearGradient id="gz-sub-3" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fb7185"/><stop offset="100%" stop-color="#e11d48"/></linearGradient>
        </defs>
        <rect x="9" y="28" width="30" height="10" rx="4" fill="url(#gz-sub-1)"/>
        <rect x="11" y="18" width="26" height="9" rx="4" fill="url(#gz-sub-2)"/>
        <rect x="13" y="9" width="22" height="8" rx="4" fill="url(#gz-sub-3)"/>
        <rect x="14" y="31" width="14" height="2.4" rx="1.2" fill="rgba(255,255,255,0.6)"/>
      </svg>`,

    tasks: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-tsk-bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fbbf24"/><stop offset="100%" stop-color="#f97316"/></linearGradient>
        </defs>
        <rect x="9" y="9" width="30" height="30" rx="10" fill="url(#gz-tsk-bg)"/>
        <path d="M17 24.5l4.8 4.8L31.5 19" stroke="#ffffff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,

    bell: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-bel-g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fde68a"/><stop offset="100%" stop-color="#f59e0b"/></linearGradient>
        </defs>
        <path d="M24 8a10 10 0 0 0-10 10v7l-3.5 5.5a1.5 1.5 0 0 0 1.3 2.3h24.4a1.5 1.5 0 0 0 1.3-2.3L34 25v-7A10 10 0 0 0 24 8z" fill="url(#gz-bel-g)"/>
        <path d="M20 35a4 4 0 0 0 8 0" fill="#d97706"/>
      </svg>`,

    settings: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-set-g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#cbd5e1"/><stop offset="100%" stop-color="#64748b"/></linearGradient>
        </defs>
        <path d="M21 7h6l1.3 4.2a13 13 0 0 1 3.2 1.8l4.1-1.5 3 5.2-3.3 2.9a13 13 0 0 1 0 3.7l3.3 2.9-3 5.2-4.1-1.5a13 13 0 0 1-3.2 1.8L27 41h-6l-1.3-4.2a13 13 0 0 1-3.2-1.8l-4.1 1.5-3-5.2 3.3-2.9a13 13 0 0 1 0-3.7l-3.3-2.9 3-5.2 4.1 1.5a13 13 0 0 1 3.2-1.8L21 7z" fill="url(#gz-set-g)"/>
        <circle cx="24" cy="24" r="6.5" fill="#6366f1"/>
        <circle cx="24" cy="24" r="3" fill="#ffffff"/>
      </svg>`,

    logout: `
      <svg viewBox="0 0 48 48" fill="none">
        <defs>
          <linearGradient id="gz-out-g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fb7185"/><stop offset="100%" stop-color="#e11d48"/></linearGradient>
        </defs>
        <rect x="9" y="9" width="18" height="30" rx="6" fill="rgba(148,163,184,0.28)" stroke="#94a3b8" stroke-width="2"/>
        <path d="M22 24h16m0 0l-5-5m5 5l-5 5" stroke="url(#gz-out-g)" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`
  };

  function svg(name) {
    return ICONS[name] || ICONS.overview;
  }

  function badge(name, cls = "") {
    return `<span class="gz-squircle ${cls}">${svg(name)}</span>`;
  }

  function hydrateDom(root = document) {
    root.querySelectorAll("[data-gz-icon]").forEach(el => {
      const name = el.getAttribute("data-gz-icon");
      el.innerHTML = svg(name);
    });
  }

  document.addEventListener("DOMContentLoaded", () => hydrateDom());
  window.GenZIcons = { svg, badge, hydrateDom };
})();
