const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const API = (location.port === "5500" || location.port === "5501")
  ? `${location.protocol}//${location.hostname}:${location.port === "5501" ? "5001" : "5000"}/api`
  : `${location.origin}/api`;
let token = sessionStorage.getItem("sb_token") || localStorage.getItem("sb_token");
if (!token) window.location.href = "index.html";

function clearSessionAndRedirect() {
  sessionStorage.removeItem("sb_token");
  sessionStorage.removeItem("sb_user");
  localStorage.removeItem("sb_token");
  localStorage.removeItem("sb_user");
  if (window.Hrdaya3D) window.Hrdaya3D.navigateWithZoom("index.html");
  else window.location.href = "index.html";
}

async function api(path, options = {}) {
  token = sessionStorage.getItem("sb_token") || localStorage.getItem("sb_token");
  const isForm = options.body instanceof FormData;
  const headers = {
    Authorization: "Bearer " + token,
    ...(options.headers || {})
  };
  if (!isForm && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  let r;
  try {
    r = await fetch(API + path, { ...options, headers });
  } catch (_netErr) {
    throw new Error(`Unable to reach HṚDAYA AI server (${API}). Check that the backend is running on http://localhost:5001.`);
  }
  const data = await r.json().catch(() => ({}));
  if (r.status === 401 && !path.startsWith("/auth/change-password") && !path.startsWith("/auth/account")) {
    clearSessionAndRedirect();
    throw new Error(data.error || "Session expired");
  }
  if (!r.ok) throw new Error(data.error || "API request failed");
  return data;
}

async function fetchBlob(path) {
  token = sessionStorage.getItem("sb_token") || localStorage.getItem("sb_token");
  const r = await fetch(API + path, {
    headers: { Authorization: "Bearer " + token }
  });
  if (r.status === 401) {
    clearSessionAndRedirect();
    throw new Error("Session expired");
  }
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw new Error(err.error || "Download failed");
  }
  const disp = r.headers.get("Content-Disposition") || "";
  const match = disp.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : "download.pdf";
  const blob = await r.blob();
  return { blob, filename };
}

async function downloadBinary(path, fallbackName = "study_buddy.pdf") {
  try {
    const { blob, filename } = await fetchBlob(path);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename || fallbackName;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  } catch (e) {
    alert(e.message);
  }
}

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

function safeUrl(u) {
  const s = String(u || "").trim();
  return /^https?:\/\//i.test(s) ? s : "";
}

function todayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function applyTheme(_theme, accent) {
  const a = accent || "indigo";
  document.documentElement.dataset.theme = "light";
  document.documentElement.dataset.accent = a;
  localStorage.setItem("sb_theme", "light");
  localStorage.setItem("sb_accent", a);
}
applyTheme("light", localStorage.getItem("sb_accent") || "indigo");

// ---------- Navigation (8 workspace modules + index.html Authentication = 9 modules) ----------
const pages = [
  ["dashboard", "Overview", "overview"],
  ["assistant", "AI Study Assistant", "assistant"],
  ["planner", "Smart Study Planner", "planner"],
  ["notes", "Smart Notes", "notes"],
  ["timer", "Focus Timer", "timer"],
  ["resources", "My Resources", "resources"],
  ["career", "Career Guidance", "career"],
  ["settings", "Settings", "settings"]
];

$("#nav").innerHTML = pages.map(p => {
  const ic = window.GenZIcons ? `<span class="nav-ic">${window.GenZIcons.svg(p[2])}</span>` : "";
  return `<a href="#${p[0]}" data-p="${p[0]}" aria-label="${p[1]}" title="${p[1]}">${ic}<span class="nav-lbl">${p[1]}</span><span class="nav-tip">${p[1]}</span></a>`;
}).join("");

{
  const sb = $("#sidebar");
  const toggleBtn = $("#rail-toggle");
  const applySidebarState = collapsed => {
    if (!sb) return;
    sb.classList.toggle("collapsed", collapsed);
    if (toggleBtn) {
      toggleBtn.setAttribute("aria-expanded", String(!collapsed));
      toggleBtn.title = collapsed ? "Expand sidebar" : "Collapse sidebar";
    }
    localStorage.setItem("sb_nav_collapsed", collapsed ? "1" : "0");
  };
  applySidebarState(localStorage.getItem("sb_nav_collapsed") === "1");
  toggleBtn?.addEventListener("click", () => {
    applySidebarState(!sb.classList.contains("collapsed"));
  });
}

function route() {
  const h = (location.hash || "#dashboard").slice(1);
  const found = pages.find(p => p[0] === h) || pages[0];
  const id = found[0];
  $$("section").forEach(s => s.classList.toggle("on", s.id === id));
  $$("nav a").forEach(a => a.classList.toggle("on", a.dataset.p === id));
  if ($("#page-title")) $("#page-title").textContent = found[1];
  $("main").scrollTop = 0;
}
addEventListener("hashchange", route);
route();

$$("[data-jump]").forEach(btn => {
  btn.onclick = () => { location.hash = btn.dataset.jump; };
});

function closeTopPopovers() {
  const np = $("#notif-popover");
  const ap = $("#acct-popover");
  if (np) np.hidden = true;
  if (ap) ap.hidden = true;
  $("#notif-bell")?.setAttribute("aria-expanded", "false");
  $("#acct-btn")?.setAttribute("aria-expanded", "false");
}

function getNotificationItems() {
  const now = new Date();
  const today = todayIso();
  const horizon = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 7);
  const items = [];
  allTasks.forEach(t => {
    if (t.completed) return;
    if (t.reminder_at && new Date(t.reminder_at) <= now) {
      items.push({
        icon: "⏰",
        title: t.title,
        detail: `Reminder due · ${t.subject_name || "General"}`,
        priority: t.priority || "Medium",
        hash: "planner"
      });
    } else if (t.due_date === today) {
      items.push({
        icon: t.task_type === "exam" ? "🎓" : "📌",
        title: t.title,
        detail: `Due today · ${t.subject_name || "General"}`,
        priority: t.priority || "Medium",
        hash: "planner"
      });
    } else if (t.due_date) {
      const due = new Date(t.due_date + "T00:00:00");
      if (due >= now && due <= horizon) {
        items.push({
          icon: t.task_type === "exam" ? "🎓" : "📄",
          title: t.title,
          detail: `Due ${t.due_date} · ${t.subject_name || "General"}`,
          priority: t.priority || "Medium",
          hash: "planner"
        });
      }
    }
  });
  return items;
}

function updateNotificationBadge() {
  const dot = $("#notif-dot");
  if (!dot) return;
  const items = getNotificationItems();
  if (items.length) {
    dot.textContent = items.length > 9 ? "9+" : String(items.length);
    dot.hidden = false;
  } else {
    dot.hidden = true;
  }
}

function renderNotificationPopover() {
  const pop = $("#notif-popover");
  const items = getNotificationItems();
  const u = currentUserProfile || {};
  const notifPrefs = u.notifications || {};
  const remindersOn = notifPrefs["Study Reminders"] !== false;

  pop.innerHTML = `
    <div class="flex-between" style="margin-bottom:8px;padding-bottom:8px;border-bottom:1px solid var(--line)">
      <b style="font-size:14px">Notifications</b>
      <span class="tag" style="margin:0">${items.length} active</span>
    </div>
    <div style="max-height:240px;overflow:auto">
      ${items.length
      ? items.slice(0, 6).map(it => `
          <div class="pop-item" data-pop-jump="${it.hash}">
            <span>${it.icon}</span>
            <div style="flex:1;min-width:0">
              <div style="font-weight:600;font-size:13px">${esc(it.title)}</div>
              <small class="up">${esc(it.detail)}</small>
            </div>
            <span class="badge ${esc(it.priority.toLowerCase())}">${esc(it.priority)}</span>
          </div>
        `).join("")
      : `<p class="sub" style="margin:8px 0;font-size:13px">${remindersOn ? "You're all caught up! No urgent reminders or deadlines in the next 7 days." : "Study Reminders are currently paused in Settings."}</p>`}
    </div>
    <div class="flex-between" style="margin-top:10px;padding-top:8px;border-top:1px solid var(--line)">
      <button class="g sm" id="pop-go-planner" type="button">Open Planner</button>
      <button class="g sm" id="pop-go-notif-set" type="button">Alert Settings</button>
    </div>
  `;
  pop.querySelectorAll("[data-pop-jump]").forEach(el => {
    el.onclick = () => { location.hash = el.dataset.popJump; closeTopPopovers(); };
  });
  $("#pop-go-planner").onclick = () => { location.hash = "planner"; closeTopPopovers(); };
  $("#pop-go-notif-set").onclick = () => { location.hash = "settings"; closeTopPopovers(); };
}

function renderAccountPopover() {
  const pop = $("#acct-popover");
  const u = currentUserProfile || JSON.parse(sessionStorage.getItem("sb_user") || "{}");
  pop.innerHTML = `
    <div style="padding-bottom:10px;margin-bottom:8px;border-bottom:1px solid var(--line)">
      <div style="font-weight:700;font-size:15px">${esc(u.name || "Student")}</div>
      ${u.course ? `<span class="tag" style="margin-top:6px;margin-bottom:0">${esc(u.course)}</span>` : `<small class="up">Student Account</small>`}
    </div>
    <div class="pop-item" id="acct-open-subj">
      <span>📚</span>
      <div><b>Manage Subjects</b><br><small class="up">${subjects.length} subject(s) added</small></div>
    </div>
    <div class="pop-item" id="acct-go-settings">
      <span>⚙</span>
      <div><b>Account &amp; Settings</b><br><small class="up">Profile, password, goals &amp; security</small></div>
    </div>
    <div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--line)">
      <button class="d sm" id="acct-logout" type="button" style="width:100%">Log out</button>
    </div>
  `;
  $("#acct-open-subj").onclick = () => { closeTopPopovers(); $("#subj-modal").hidden = false; };
  $("#acct-go-settings").onclick = () => { closeTopPopovers(); location.hash = "settings"; };
  $("#acct-logout").onclick = () => { closeTopPopovers(); performLogout(); };
}

$("#notif-bell").onclick = e => {
  e.stopPropagation();
  const pop = $("#notif-popover");
  const willOpen = pop.hidden;
  closeTopPopovers();
  if (willOpen) {
    renderNotificationPopover();
    pop.hidden = false;
    $("#notif-bell").setAttribute("aria-expanded", "true");
  }
};

$("#acct-btn").onclick = e => {
  e.stopPropagation();
  const pop = $("#acct-popover");
  const willOpen = pop.hidden;
  closeTopPopovers();
  if (willOpen) {
    renderAccountPopover();
    pop.hidden = false;
    $("#acct-btn").setAttribute("aria-expanded", "true");
  }
};

document.addEventListener("click", e => {
  if (!e.target.closest(".top-pop-wrap")) closeTopPopovers();
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") closeTopPopovers();
});

// ---------- Shared State ----------
let currentUserProfile = null;
let subjects = [];
let allTasks = [];
let notes = [];
let resources = [];

function populateSubjectSelects() {
  const opts = subjects.map(s => `<option value="${s.id}">${esc(s.name)}</option>`).join("");
  ["#c-subj", "#n-filter-subj", "#r-filter-subj"].forEach(sel => {
    const el = $(sel);
    if (!el) return;
    const prev = el.value;
    el.innerHTML = `<option value="">All Subjects</option>` + opts;
    if (prev) el.value = prev;
  });
  ["#t-subj", "#n-subj", "#f-subj", "#rf-subj"].forEach(sel => {
    const el = $(sel);
    if (!el) return;
    const prev = el.value;
    el.innerHTML = `<option value="">${sel === "#f-subj" ? "No subject linked" : "General"}</option>` + opts;
    if (prev) el.value = prev;
  });
}

// ---------- Subject Manager Modal ----------
let editingSubjectId = null;

function renderSubjectManager() {
  if (!subjects.length) {
    $("#sm-list").innerHTML = `<p class="sub" style="margin:0">No subjects added yet.</p>`;
    return;
  }
  $("#sm-list").innerHTML = subjects.map(s => `
    <div class="row">
      <div class="ic">📖</div>
      <div><b>${esc(s.name)}</b><br><small class="up">${esc(s.code || "No code")} · Grade ${esc(s.grade || "—")}</small></div>
      <div class="st flex-gap">
        <button class="g sm" data-sm-edit="${s.id}" type="button">Edit</button>
        <button class="g sm" data-sm-del="${s.id}" type="button">Delete</button>
      </div>
    </div>
  `).join("");
  $$("[data-sm-edit]").forEach(b => {
    b.onclick = () => {
      const s = subjects.find(x => x.id === +b.dataset.smEdit);
      if (!s) return;
      editingSubjectId = s.id;
      $("#sm-name").value = s.name;
      $("#sm-code").value = s.code || "";
      $("#sm-grade").value = s.grade || "";
      $("#sm-save").textContent = "Update Subject";
      $("#sm-cancel").hidden = false;
    };
  });
  $$("[data-sm-del]").forEach(b => {
    b.onclick = async () => {
      try {
        await api(`/subjects/${b.dataset.smDel}`, { method: "DELETE" });
        await loadSubjects();
        await loadDashboard();
      } catch (e) { alert(e.message); }
    };
  });
}

async function loadSubjects() {
  subjects = await api("/subjects");
  populateSubjectSelects();
  renderSubjectManager();
}

$("#open-subj-mgr").onclick = () => { $("#subj-modal").hidden = false; };
$("#close-subj-mgr").onclick = () => { $("#subj-modal").hidden = true; };
$("#sm-cancel").onclick = () => {
  editingSubjectId = null;
  $("#sm-name").value = "";
  $("#sm-code").value = "";
  $("#sm-grade").value = "";
  $("#sm-save").textContent = "Add Subject";
  $("#sm-cancel").hidden = true;
};
$("#sm-save").onclick = async () => {
  const payload = {
    name: $("#sm-name").value.trim(),
    code: $("#sm-code").value.trim(),
    grade: $("#sm-grade").value.trim()
  };
  if (!payload.name) return alert("Enter a subject name.");
  try {
    if (editingSubjectId) {
      await api(`/subjects/${editingSubjectId}`, { method: "PATCH", body: JSON.stringify(payload) });
    } else {
      await api("/subjects", { method: "POST", body: JSON.stringify(payload) });
    }
    $("#sm-cancel").click();
    await loadSubjects();
    await loadDashboard();
  } catch (e) { alert(e.message); }
};

// ---------- Module 2: Dashboard ----------
function updateGreeting(name) {
  const h = new Date().getHours();
  const g = h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
  const first = (name || "Student").trim().split(/\s+/)[0];
  $("#hi").textContent = `${g}, ${first}`;
  if ($("#acct-name")) $("#acct-name").textContent = (name || "Student").trim();
  if ($("#acct-av")) $("#acct-av").textContent = (first[0] || "S").toUpperCase();
  $("#today-label").textContent = new Date().toLocaleDateString(undefined, {
    weekday: "long", month: "short", day: "numeric", year: "numeric"
  });
}

function renderWeeklyBars(weekly) {
  const days = weekly && weekly.length ? weekly : [
    { day: "Mon", minutes: 0 }, { day: "Tue", minutes: 0 }, { day: "Wed", minutes: 0 },
    { day: "Thu", minutes: 0 }, { day: "Fri", minutes: 0 }, { day: "Sat", minutes: 0 }, { day: "Sun", minutes: 0 }
  ];
  const W = 420;
  const H = 90;
  const maxVal = Math.max(30, ...days.map(d => d.minutes || 0));
  const pts = days.map((d, i) => {
    const x = 14 + (i * (W - 28)) / Math.max(1, days.length - 1);
    const y = H - 18 - (((d.minutes || 0) / maxVal) * (H - 32));
    return { x, y, ...d };
  });

  const pathD = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
  const areaD = `${pathD} L ${pts[pts.length - 1].x.toFixed(1)} ${H - 12} L ${pts[0].x.toFixed(1)} ${H - 12} Z`;
  const best = pts.reduce((a, b) => ((b.minutes || 0) >= (a.minutes || 0) ? b : a), pts[0]);
  if ($("#d-spark-tip")) $("#d-spark-tip").textContent = `${best.day}: ${best.minutes || 0} mins`;

  $("#d-bars").innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="width:100%;height:100%;display:block">
      <defs>
        <linearGradient id="sbSparkFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#3b82f6" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="#3b82f6" stop-opacity="0.02"/>
        </linearGradient>
      </defs>
      <path d="${areaD}" fill="url(#sbSparkFill)"/>
      <path d="${pathD}" fill="none" stroke="#3b82f6" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
      <line x1="${best.x.toFixed(1)}" y1="${best.y.toFixed(1)}" x2="${best.x.toFixed(1)}" y2="${H - 12}" stroke="#93c5fd" stroke-dasharray="3 3" stroke-width="1.2"/>
      ${pts.map(p => `
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${p === best ? 4.5 : 3}" fill="${p === best ? "#3b82f6" : "#93c5fd"}" stroke="#fff" stroke-width="1.5">
          <title>${esc(p.day)}: ${p.minutes || 0} mins</title>
        </circle>
        <text x="${p.x.toFixed(1)}" y="${H - 1}" text-anchor="middle" font-size="9" fill="#6b7280">${esc(p.day)}</text>
      `).join("")}
    </svg>
  `;
}

if ($("#card-subj-jump")) {
  $("#card-subj-jump").onclick = () => { $("#subj-modal").hidden = false; };
}

$$(".dash-tab").forEach(btn => {
  btn.onclick = () => {
    $$(".dash-tab").forEach(b => b.classList.toggle("on", b === btn));
    const tab = btn.dataset.dtab;
    $("#d-plan").hidden = tab !== "today";
    $("#d-deadlines").hidden = tab !== "deadlines";
    $("#d-activity").hidden = tab !== "activity";
  };
});

async function loadDashboard() {
  try {
    const d = await api("/dashboard");
    updateGreeting(d.user?.name);
    $("#d-subj").textContent = d.subjects ?? 0;
    $("#d-notes").textContent = d.notes ?? 0;
    $("#d-pending").textContent = d.tasks_pending ?? 0;
    const hrs = (Number(d.focus_minutes || 0) / 60).toFixed(1);
    if ($("#d-hrs-hero")) $("#d-hrs-hero").textContent = `${hrs} hrs`;
    if ($("#d-goal-summary")) $("#d-goal-summary").textContent = `Today: ${d.today_focus_minutes || 0} / ${d.daily_study_goal_mins || 120} mins`;
    const pct = d.tasks_total ? Math.round((d.tasks_done / d.tasks_total) * 100) : 0;
    $("#d-progress").textContent = `${pct}% (${d.tasks_done}/${d.tasks_total})`;
    if ($("#d-pct-chip")) $("#d-pct-chip").textContent = `${pct}% done`;

    // Today's Tasks
    const gz = name => (window.GenZIcons ? window.GenZIcons.badge(name, "sm") : "");
    const todayTasks = d.today_tasks || [];
    $("#d-plan").innerHTML = todayTasks.length
      ? todayTasks.map(t => `
        <div class="row">
          ${gz(t.task_type === "exam" ? "career" : (t.task_type === "assignment" ? "notes" : "planner"))}
          <div style="flex:1;min-width:0">
            <b style="${t.completed ? "text-decoration:line-through;color:var(--mu)" : ""}">${esc(t.title)}</b>
            <br><small class="up">${esc(t.subject_name || "General")} ${t.start_time ? "· " + esc(t.start_time) : ""}</small>
          </div>
          <span class="badge ${esc((t.priority || "Medium").toLowerCase())}">${esc(t.priority || "Medium")}</span>
          <input type="checkbox" style="width:auto;cursor:pointer" data-dash-task="${t.id}" ${t.completed ? "checked" : ""} title="Mark completed">
        </div>
      `).join("")
      : `<p class="sub" style="margin:0">No tasks scheduled today. Add one in Smart Study Planner.</p>`;

    $$("[data-dash-task]").forEach(c => {
      c.onchange = async () => {
        await api(`/tasks/${c.dataset.dashTask}`, { method: "PATCH", body: JSON.stringify({ completed: c.checked }) });
        await Promise.all([loadTasks(), loadDashboard()]);
      };
    });

    // Upcoming Deadlines
    const deadlines = d.upcoming_deadlines || [];
    $("#d-deadlines").innerHTML = deadlines.length
      ? deadlines.map(dl => `
        <div class="row">
          ${gz(dl.task_type === "exam" ? "career" : "notes")}
          <div style="flex:1;min-width:0">
            <b>${esc(dl.title)}</b>
            <br><small class="up">${esc((dl.task_type || "study").toUpperCase())} · ${esc(dl.subject_name || "General")} · Due ${esc(dl.due_date)}</small>
          </div>
          <span class="st badge ${esc((dl.priority || "Medium").toLowerCase())}">${dl.days_left === 0 ? "Today" : `${dl.days_left}d left`}</span>
        </div>
      `).join("")
      : `<p class="sub" style="margin:0">No upcoming assignments or exams in the next 14 days.</p>`;

    // Recent Activity
    const act = d.recent_activity || [];
    $("#d-activity").innerHTML = act.length
      ? act.map(a => `
        <div class="row">
          ${gz(a.kind === "note" ? "notes" : "timer")}
          <div><b>${esc(a.title)}</b><br><small class="up">${esc(a.meta || "")}</small></div>
        </div>
      `).join("")
      : `<p class="sub" style="margin:0">Start studying or creating notes to see your recent activity.</p>`;

    renderWeeklyBars(d.weekly_focus || []);
  } catch (e) { }
}

$("#dgo").onclick = () => {
  const q = $("#dq").value.trim();
  if (!q) return;
  location.hash = "assistant";
  askAssistant(q);
  $("#dq").value = "";
};
$("#d-ai-btn")?.addEventListener("click", async () => {
  const btn = $("#d-ai-btn");
  const out = $("#d-ai-rec");
  if (!out) return;
  btn.disabled = true;
  out.hidden = false;
  out.textContent = "Generating personalized study recommendations with Gemini…";
  try {
    const d = await api("/dashboard/recommendations", { method: "POST" });
    out.textContent = d.recommendations;
  } catch (e) {
    out.textContent = e.message;
  } finally {
    btn.disabled = false;
  }
});
$("#f-ai-btn")?.addEventListener("click", async () => {
  const btn = $("#f-ai-btn");
  const out = $("#f-ai-sug");
  if (!out) return;
  btn.disabled = true;
  out.hidden = false;
  out.textContent = "Analyzing focus performance with Gemini…";
  try {
    const d = await api("/focus/suggestions", { method: "POST" });
    out.textContent = d.suggestions;
  } catch (e) {
    out.textContent = e.message;
  } finally {
    btn.disabled = false;
  }
});
$("#dq").onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    $("#dgo").click();
  }
};
["#dq", "#cq"].forEach(sel => {
  const el = $(sel);
  if (!el) return;
  const clearAutofill = () => {
    if (el.dataset.userTyped === "1") return;
    const val = (el.value || "").trim();
    if (val && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val)) el.value = "";
  };
  el.value = "";
  el.addEventListener("input", () => { el.dataset.userTyped = "1"; });
  setTimeout(clearAutofill, 200);
  setTimeout(clearAutofill, 600);
});

// ---------- Module 3: AI Study Assistant ----------
let chatSessions = [];
let activeSessionId = null;
let assistantMode = "general";

function renderChatMessages(msgs) {
  if (!msgs || !msgs.length) {
    $("#chat").innerHTML = `<div class="msg">Hey! What are we studying today? Ask about a topic like the OSI model, walk through a tough problem, or drop some code you want to debug together.</div>`;
    return;
  }
  $("#chat").innerHTML = msgs.map(m => `<div class="msg ${m.role === "user" ? "me" : ""}">${esc(m.content)}</div>`).join("");
  $("#chat").scrollTop = 1e9;
}

function appendChatMessage(text, isUser) {
  const d = document.createElement("div");
  d.className = "msg" + (isUser ? " me" : "");
  d.textContent = text;
  $("#chat").append(d);
  $("#chat").scrollTop = 1e9;
}

function renderChatSidebar() {
  if (!chatSessions.length) {
    $("#chat-sessions").innerHTML = `<p class="sub" style="margin:0">No saved conversations yet.</p>`;
    return;
  }
  $("#chat-sessions").innerHTML = chatSessions.map(s => `
    <div style="display:flex;gap:6px;align-items:stretch;margin-bottom:8px">
      <button class="${s.id === activeSessionId ? "on" : ""}" data-csess="${s.id}" style="margin-bottom:0;flex:1" type="button">
        ${esc(s.title)}
        <small>${esc(s.subject_name || "General")} · ${s.message_count} msgs</small>
      </button>
      <button class="g sm" data-cdel="${s.id}" type="button" title="Delete chat">×</button>
    </div>
  `).join("");
  $$("[data-csess]").forEach(b => {
    b.onclick = () => selectChatSession(+b.dataset.csess);
  });
  $$("[data-cdel]").forEach(b => {
    b.onclick = async () => {
      await api(`/assistant/sessions/${b.dataset.cdel}`, { method: "DELETE" });
      if (activeSessionId === +b.dataset.cdel) {
        activeSessionId = null;
        renderChatMessages([]);
        $("#c-pdf").disabled = true;
      }
      await loadChatSessions();
    };
  });
}

async function selectChatSession(id) {
  const s = await api(`/assistant/sessions/${id}`);
  activeSessionId = s.id;
  $("#c-pdf").disabled = false;
  renderChatSidebar();
  renderChatMessages(s.messages || []);
}

async function loadChatSessions() {
  chatSessions = await api("/assistant/sessions");
  renderChatSidebar();
  if (!activeSessionId && chatSessions.length) {
    await selectChatSession(chatSessions[0].id);
  }
}

$$("[data-cmode]").forEach(c => {
  c.onclick = () => {
    $$("[data-cmode]").forEach(x => x.classList.remove("on"));
    c.classList.add("on");
    assistantMode = c.dataset.cmode;
  };
});

$("#c-new").onclick = () => {
  activeSessionId = null;
  $("#c-pdf").disabled = true;
  renderChatSidebar();
  renderChatMessages([]);
  $("#cq").focus();
};

async function askAssistant(q) {
  if (!q.trim()) return;
  if (!activeSessionId) $("#chat").innerHTML = "";
  appendChatMessage(q, true);
  $("#cgo").disabled = true;
  try {
    const subjVal = $("#c-subj").value;
    const d = await api("/assistant/ask", {
      method: "POST",
      body: JSON.stringify({
        session_id: activeSessionId,
        question: q,
        mode: assistantMode,
        subject_id: subjVal ? +subjVal : null
      })
    });
    activeSessionId = d.session_id;
    $("#c-pdf").disabled = false;
    appendChatMessage(d.answer, false);
    await loadChatSessions();
  } catch (e) {
    appendChatMessage("Assistant error: " + e.message, false);
  } finally {
    $("#cgo").disabled = false;
  }
}

$("#cgo").onclick = () => { askAssistant($("#cq").value); $("#cq").value = ""; };
$("#cq").onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    $("#cgo").click();
  }
};
$("#c-pdf").onclick = () => {
  if (activeSessionId) downloadBinary(`/assistant/sessions/${activeSessionId}/pdf`, `study_chat_${activeSessionId}.pdf`);
};

// ---------- Module 4: Smart Study Planner (Google Calendar UI + Generative AI Timetable) ----------
let plannerView = "week";
let plannerFocusDate = todayIso();
let miniCalDate = new Date();
let editingTaskId = null;
let selectedTaskType = "study";
let savedTimetables = [];
let latestTimetable = null;
let plannerGridScrolled = false;

function parseIsoDate(iso) {
  const [y, m, d] = (iso || todayIso()).split("-").map(Number);
  return new Date(y, m - 1, d);
}

function toIsoDate(dt) {
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
}

function parseClockMinutes(str) {
  if (!str) return null;
  const m = String(str).trim().match(/^(\d{1,2}):(\d{2})(?:\s*(am|pm))?$/i);
  if (!m) return null;
  let hh = parseInt(m[1], 10);
  const mm = parseInt(m[2], 10);
  const ap = (m[3] || "").toLowerCase();
  if (ap === "pm" && hh < 12) hh += 12;
  if (ap === "am" && hh === 12) hh = 0;
  if (hh < 0 || hh > 23 || mm < 0 || mm > 59) return null;
  return hh * 60 + mm;
}

function parseTimeRange(rangeStr) {
  if (!rangeStr || !String(rangeStr).includes("-")) return { start: null, end: null };
  const [a, b] = String(rangeStr).split("-", 2).map(s => s.trim());
  const sm = parseClockMinutes(a);
  const em = parseClockMinutes(b);
  return { start: sm, end: em };
}

function formatHourLabel(h) {
  if (h === 0) return "12 AM";
  if (h < 12) return `${h} AM`;
  if (h === 12) return "12 PM";
  return `${h - 12} PM`;
}

function getCalColor(kind) {
  if (kind === "exam") return "#fca5a5";
  if (kind === "assignment") return "#fde68a";
  if (kind === "ai") return "#c4b5fd";
  return "#7dd3fc";
}

function activeCalFilters() {
  return {
    study: $("#cal-filter-study")?.checked ?? true,
    assignment: $("#cal-filter-assignment")?.checked ?? true,
    exam: $("#cal-filter-exam")?.checked ?? true,
    ai: $("#cal-filter-ai")?.checked ?? true,
    q: ($("#gcal-search")?.value || "").trim().toLowerCase()
  };
}

function setPlannerView(v) {
  plannerView = v;
  $("#gcal-view-day").classList.toggle("g", v !== "day");
  $("#gcal-view-week").classList.toggle("g", v !== "week");
  $("#gcal-view-month").classList.toggle("g", v !== "month");
  $("#gcal-view-tasks").classList.toggle("g", v !== "tasks");
  $("#planner-timegrid-wrap").hidden = !(v === "day" || v === "week");
  $("#planner-month-wrap").hidden = v !== "month";
  $("#planner-tasks-wrap").hidden = v !== "tasks";
  renderPlannerView();
}

$("#gcal-view-day").onclick = () => setPlannerView("day");
$("#gcal-view-week").onclick = () => setPlannerView("week");
$("#gcal-view-month").onclick = () => setPlannerView("month");
$("#gcal-view-tasks").onclick = () => setPlannerView("tasks");

$("#gcal-today").onclick = () => {
  plannerFocusDate = todayIso();
  miniCalDate = parseIsoDate(plannerFocusDate);
  renderPlannerView();
};

$("#gcal-prev").onclick = () => {
  const dt = parseIsoDate(plannerFocusDate);
  if (plannerView === "day") dt.setDate(dt.getDate() - 1);
  else if (plannerView === "month") dt.setMonth(dt.getMonth() - 1);
  else dt.setDate(dt.getDate() - 7);
  plannerFocusDate = toIsoDate(dt);
  miniCalDate = new Date(dt);
  renderPlannerView();
};

$("#gcal-next").onclick = () => {
  const dt = parseIsoDate(plannerFocusDate);
  if (plannerView === "day") dt.setDate(dt.getDate() + 1);
  else if (plannerView === "month") dt.setMonth(dt.getMonth() + 1);
  else dt.setDate(dt.getDate() + 7);
  plannerFocusDate = toIsoDate(dt);
  miniCalDate = new Date(dt);
  renderPlannerView();
};

$("#gcal-mini-prev").onclick = () => {
  miniCalDate.setMonth(miniCalDate.getMonth() - 1);
  renderMiniCalendar();
};
$("#gcal-mini-next").onclick = () => {
  miniCalDate.setMonth(miniCalDate.getMonth() + 1);
  renderMiniCalendar();
};

["#cal-filter-study", "#cal-filter-assignment", "#cal-filter-exam", "#cal-filter-ai", "#gcal-search"].forEach(sel => {
  const el = $(sel);
  if (el) el.addEventListener(el.type === "checkbox" ? "change" : "input", renderPlannerView);
});

function renderMiniCalendar() {
  const y = miniCalDate.getFullYear();
  const m = miniCalDate.getMonth();
  $("#gcal-mini-title").textContent = miniCalDate.toLocaleDateString(undefined, { month: "long", year: "numeric" });
  const first = new Date(y, m, 1);
  const startOffset = first.getDay();
  const gridStart = new Date(y, m, 1 - startOffset);
  const todayStr = todayIso();
  const hdrs = ["S", "M", "T", "W", "T", "F", "S"].map(h => `<div class="gcal-mini-hdr">${h}</div>`).join("");
  const cells = Array.from({ length: 42 }, (_, i) => {
    const dt = new Date(gridStart.getFullYear(), gridStart.getMonth(), gridStart.getDate() + i);
    const iso = toIsoDate(dt);
    const cls = [
      "gcal-mini-day",
      dt.getMonth() !== m ? "muted" : "",
      iso === todayStr ? "today" : "",
      iso === plannerFocusDate ? "sel" : ""
    ].filter(Boolean).join(" ");
    return `<button class="${cls}" data-mini-iso="${iso}" type="button">${dt.getDate()}</button>`;
  }).join("");
  $("#gcal-mini").innerHTML = hdrs + cells;
  $$("[data-mini-iso]").forEach(b => {
    b.onclick = () => {
      plannerFocusDate = b.dataset.miniIso;
      miniCalDate = parseIsoDate(plannerFocusDate);
      if (plannerView === "tasks") setPlannerView("day");
      else renderPlannerView();
    };
  });
}

function getFilteredCalendarItems() {
  const f = activeCalFilters();
  const taskItems = allTasks.filter(t => {
    const tt = t.task_type || "study";
    if (!f[tt]) return false;
    if (f.q && !(t.title || "").toLowerCase().includes(f.q) && !(t.subject_name || "").toLowerCase().includes(f.q)) return false;
    return true;
  });

  const aiItems = [];
  if (f.ai && latestTimetable && Array.isArray(latestTimetable.slots)) {
    latestTimetable.slots.forEach((slot, idx) => {
      const subj = String(slot.subject || "").trim();
      const topic = String(slot.topic || slot.activity || "Study Session").trim();
      const title = subj ? `${subj}: ${topic}` : topic;
      if (f.q && !title.toLowerCase().includes(f.q)) return;
      const { start, end } = parseTimeRange(slot.time);
      aiItems.push({
        isAiSlot: true,
        slotIdx: idx,
        title,
        subject: subj,
        topic,
        date: slot.date || plannerFocusDate,
        startMins: start,
        endMins: end,
        timeLabel: slot.time || "",
        priority: slot.priority || "Medium"
      });
    });
  }
  return { taskItems, aiItems };
}

function renderTimeGrid(days) {
  const HOUR_H = 52;
  const colsTemplate = `58px repeat(${days.length}, minmax(105px, 1fr))`;
  const todayStr = todayIso();
  const { taskItems, aiItems } = getFilteredCalendarItems();
  const dayNames = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];

  const headerHtml = `
    <div class="gcal-head" style="grid-template-columns:${colsTemplate}">
      <div class="gcal-head-gutter">GMT+5:30</div>
      ${days.map(dt => {
    const iso = toIsoDate(dt);
    return `<div class="gcal-head-day ${iso === todayStr ? "is-today" : ""}">
          <small>${dayNames[dt.getDay()]}</small>
          <b>${dt.getDate()}</b>
        </div>`;
  }).join("")}
    </div>
  `;

  // All-day / untimed tasks strip
  const allDayHtml = `
    <div class="gcal-allday" style="grid-template-columns:${colsTemplate}">
      <div class="gcal-head-gutter" style="padding-top:6px">All day</div>
      ${days.map(dt => {
    const iso = toIsoDate(dt);
    const chips = taskItems
      .filter(t => (t.scheduled_date || t.due_date) === iso && parseClockMinutes(t.start_time) === null)
      .map(t => `<div class="gcal-allday-chip ${t.completed ? "done" : ""}" style="background:${getCalColor(t.task_type)}" data-gcal-task="${t.id}">${esc(t.title)}</div>`)
      .join("");
    const aiUntimed = aiItems
      .filter(a => a.date === iso && a.startMins === null)
      .map(a => `<div class="gcal-allday-chip" style="background:${getCalColor("ai")}" data-gcal-aislot="${a.slotIdx}">✨ ${esc(a.title)}</div>`)
      .join("");
    return `<div class="gcal-allday-cell">${chips}${aiUntimed}</div>`;
  }).join("")}
    </div>
  `;

  const timeColHtml = `<div class="gcal-time-col">${Array.from({ length: 24 }, (_, h) => `<div class="gcal-time-lbl">${formatHourLabel(h)}</div>`).join("")}</div>`;

  const now = new Date();
  const nowMins = now.getHours() * 60 + now.getMinutes();

  const dayColsHtml = days.map(dt => {
    const iso = toIsoDate(dt);
    const hoursHtml = Array.from({ length: 24 }, (_, h) =>
      `<div class="gcal-hour-cell" data-gcal-date="${iso}" data-gcal-hour="${h}"></div>`
    ).join("");

    const timedEvents = [];
    taskItems.forEach(t => {
      if ((t.scheduled_date || t.due_date) !== iso) return;
      const sm = parseClockMinutes(t.start_time);
      if (sm === null) return;
      let em = parseClockMinutes(t.end_time);
      if (em === null || em <= sm) em = Math.min(24 * 60, sm + 60);
      timedEvents.push({
        kind: "task",
        id: t.id,
        title: t.title,
        sub: `${t.start_time}${t.end_time ? " – " + t.end_time : ""}${t.subject_name ? " · " + t.subject_name : ""}`,
        color: getCalColor(t.task_type),
        done: t.completed,
        sm,
        em
      });
    });

    aiItems.forEach(a => {
      if (a.date !== iso || a.startMins === null) return;
      const em = a.endMins && a.endMins > a.startMins ? a.endMins : Math.min(24 * 60, a.startMins + 60);
      timedEvents.push({
        kind: "ai",
        slotIdx: a.slotIdx,
        title: `✨ ${a.title}`,
        sub: a.timeLabel,
        color: getCalColor("ai"),
        done: false,
        sm: a.startMins,
        em
      });
    });

    const eventsHtml = timedEvents.map(ev => {
      const top = (ev.sm / 60) * HOUR_H;
      const height = Math.max(24, ((ev.em - ev.sm) / 60) * HOUR_H - 2);
      const attr = ev.kind === "task" ? `data-gcal-task="${ev.id}"` : `data-gcal-aislot="${ev.slotIdx}"`;
      return `<div class="gcal-ev ${ev.done ? "done" : ""} ${ev.kind === "ai" ? "is-ai" : ""}" style="top:${top}px;height:${height}px;background:${ev.color}" ${attr}>
        ${esc(ev.title)}
        <small>${esc(ev.sub)}</small>
      </div>`;
    }).join("");

    const nowLineHtml = iso === todayStr ? `<div class="gcal-now-line" style="top:${(nowMins / 60) * HOUR_H}px"></div>` : "";
    return `<div class="gcal-day-col">${hoursHtml}${eventsHtml}${nowLineHtml}</div>`;
  }).join("");

  const wrap = $("#planner-timegrid-wrap");
  const prevScroll = wrap.querySelector(".gcal-grid-scroll")?.scrollTop;
  wrap.innerHTML = `
    <div class="scroll">${headerHtml}${allDayHtml}
      <div class="gcal-grid-scroll">
        <div class="gcal-body" style="grid-template-columns:${colsTemplate}">${timeColHtml}${dayColsHtml}</div>
      </div>
    </div>
  `;

  const scroller = wrap.querySelector(".gcal-grid-scroll");
  if (scroller) {
    if (prevScroll !== undefined) scroller.scrollTop = prevScroll;
    else if (!plannerGridScrolled) { scroller.scrollTop = 7 * HOUR_H; plannerGridScrolled = true; }
  }

  wrap.querySelectorAll("[data-gcal-date]").forEach(cell => {
    cell.onclick = () => {
      const h = parseInt(cell.dataset.gcalHour, 10);
      const st = `${String(h).padStart(2, "0")}:00`;
      const en = `${String(Math.min(23, h + 1)).padStart(2, "0")}:00`;
      openGcalEventModal({ scheduled_date: cell.dataset.gcalDate, due_date: cell.dataset.gcalDate, start_time: st, end_time: en });
    };
  });

  wrap.querySelectorAll("[data-gcal-task]").forEach(el => {
    el.onclick = e => {
      e.stopPropagation();
      const t = allTasks.find(x => x.id === +el.dataset.gcalTask);
      if (t) openGcalEventModal(t);
    };
  });

  wrap.querySelectorAll("[data-gcal-aislot]").forEach(el => {
    el.onclick = e => {
      e.stopPropagation();
      const slot = latestTimetable?.slots?.[+el.dataset.gcalAislot];
      if (!slot) return;
      const [st, en] = String(slot.time || "").split("-").map(s => s.trim());
      openGcalEventModal({
        title: slot.subject ? `${slot.subject}: ${slot.topic || ""}` : (slot.topic || "Study Session"),
        scheduled_date: slot.date || plannerFocusDate,
        due_date: slot.date || plannerFocusDate,
        start_time: st || "09:00",
        end_time: en || "10:00",
        priority: slot.priority || "Medium",
        task_type: "study"
      });
    };
  });
}

function renderMonthGrid(ref) {
  const y = ref.getFullYear();
  const m = ref.getMonth();
  const first = new Date(y, m, 1);
  const gridStart = new Date(y, m, 1 - first.getDay());
  const todayStr = todayIso();
  const { taskItems, aiItems } = getFilteredCalendarItems();
  const hdrs = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"].map(d => `<div class="gcal-month-hdr">${d}</div>`).join("");
  const cells = Array.from({ length: 42 }, (_, i) => {
    const dt = new Date(gridStart.getFullYear(), gridStart.getMonth(), gridStart.getDate() + i);
    const iso = toIsoDate(dt);
    const dayTasks = taskItems.filter(t => (t.scheduled_date || t.due_date) === iso);
    const dayAi = aiItems.filter(a => a.date === iso);
    const chips = [
      ...dayTasks.map(t => `<div class="gcal-allday-chip ${t.completed ? "done" : ""}" style="background:${getCalColor(t.task_type)}" data-gcal-task="${t.id}">${t.start_time ? esc(t.start_time) + " " : ""}${esc(t.title)}</div>`),
      ...dayAi.map(a => `<div class="gcal-allday-chip" style="background:${getCalColor("ai")}">✨ ${esc(a.title)}</div>`)
    ].slice(0, 4).join("");
    return `<div class="gcal-month-cell" data-month-iso="${iso}">
      <span class="gcal-month-num ${iso === todayStr ? "today" : ""}" style="${dt.getMonth() !== m ? "opacity:.45" : ""}">${dt.getDate()}</span>
      ${chips}
    </div>`;
  }).join("");

  $("#planner-month-wrap").innerHTML = `<div class="gcal-month-grid">${hdrs}${cells}</div>`;
  $$("[data-month-iso]").forEach(c => {
    c.onclick = () => openGcalEventModal({ scheduled_date: c.dataset.monthIso, due_date: c.dataset.monthIso, start_time: "09:00", end_time: "10:00" });
  });
  $("#planner-month-wrap").querySelectorAll("[data-gcal-task]").forEach(el => {
    el.onclick = e => {
      e.stopPropagation();
      const t = allTasks.find(x => x.id === +el.dataset.gcalTask);
      if (t) openGcalEventModal(t);
    };
  });
}

function renderPlannerView() {
  renderMiniCalendar();
  const ref = parseIsoDate(plannerFocusDate);
  if (plannerView === "day") {
    $("#cal-title").textContent = ref.toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric", year: "numeric" });
    renderTimeGrid([ref]);
  } else if (plannerView === "week") {
    const start = new Date(ref.getFullYear(), ref.getMonth(), ref.getDate() - ref.getDay());
    const end = new Date(start.getFullYear(), start.getMonth(), start.getDate() + 6);
    const m1 = start.toLocaleDateString(undefined, { month: "short" });
    const m2 = end.toLocaleDateString(undefined, { month: "short" });
    $("#cal-title").textContent = m1 === m2 ? `${m1} ${end.getFullYear()}` : `${m1} – ${m2} ${end.getFullYear()}`;
    const days = Array.from({ length: 7 }, (_, i) => new Date(start.getFullYear(), start.getMonth(), start.getDate() + i));
    renderTimeGrid(days);
  } else if (plannerView === "month") {
    $("#cal-title").textContent = ref.toLocaleDateString(undefined, { month: "long", year: "numeric" });
    renderMonthGrid(ref);
  } else {
    $("#cal-title").textContent = "Tasks & Deadlines";
  }
}

// Floating Google Calendar Event / Task Modal
function setModalTaskType(t) {
  selectedTaskType = t || "study";
  $$(".gcal-type-pill").forEach(p => p.classList.toggle("on", p.dataset.ttype === selectedTaskType));
}
$$(".gcal-type-pill").forEach(p => { p.onclick = () => setModalTaskType(p.dataset.ttype); });

function openGcalEventModal(prefill = {}) {
  editingTaskId = prefill.id || null;
  $("#gcal-modal-head").textContent = editingTaskId ? "Edit Study Event" : "New Study Event";
  $("#tq").value = prefill.title || "";
  setModalTaskType(prefill.task_type || "study");
  $("#tsched").value = prefill.scheduled_date || plannerFocusDate;
  $("#tdue").value = prefill.due_date || prefill.scheduled_date || plannerFocusDate;
  $("#tstart").value = prefill.start_time || "09:00";
  $("#tend").value = prefill.end_time || "10:00";
  $("#t-subj").value = prefill.subject_id || "";
  $("#t-prio").value = prefill.priority || "Medium";
  $("#trem").value = prefill.reminder_at ? prefill.reminder_at.slice(0, 16) : "";
  $("#tnotes").value = prefill.notes || "";
  $("#gcal-ev-done").hidden = !editingTaskId;
  $("#gcal-ev-done").textContent = prefill.completed ? "↺ Mark Pending" : "✓ Mark Done";
  $("#gcal-ev-del").hidden = !editingTaskId;
  $("#gcal-event-modal").hidden = false;
  setTimeout(() => $("#tq").focus(), 40);
}

function closeGcalEventModal() {
  editingTaskId = null;
  $("#gcal-event-modal").hidden = true;
}

$("#gcal-create-btn").onclick = () => openGcalEventModal({ scheduled_date: plannerFocusDate, due_date: plannerFocusDate, start_time: "09:00", end_time: "10:00" });
$("#t-add-inline").onclick = () => openGcalEventModal({ scheduled_date: plannerFocusDate, due_date: plannerFocusDate });
$("#close-gcal-event").onclick = closeGcalEventModal;
$("#gcal-ev-cancel").onclick = closeGcalEventModal;

$("#gcal-ev-done").onclick = async () => {
  if (!editingTaskId) return;
  const cur = allTasks.find(x => x.id === editingTaskId);
  await api(`/tasks/${editingTaskId}`, { method: "PATCH", body: JSON.stringify({ completed: !(cur && cur.completed) }) });
  closeGcalEventModal();
  await Promise.all([loadTasks(), loadDashboard()]);
};

$("#gcal-ev-del").onclick = async () => {
  if (!editingTaskId) return;
  await api(`/tasks/${editingTaskId}`, { method: "DELETE" });
  closeGcalEventModal();
  await Promise.all([loadTasks(), loadDashboard()]);
};

$("#tgo").onclick = async () => {
  const payload = {
    title: $("#tq").value.trim(),
    subject_id: $("#t-subj").value ? +$("#t-subj").value : null,
    task_type: selectedTaskType,
    priority: $("#t-prio").value,
    due_date: $("#tdue").value || null,
    scheduled_date: $("#tsched").value || null,
    start_time: $("#tstart").value || "",
    end_time: $("#tend").value || "",
    reminder_at: $("#trem").value || null,
    notes: $("#tnotes").value.trim()
  };
  if (!payload.title) return alert("Enter an event or task title.");
  try {
    if (editingTaskId) {
      await api(`/tasks/${editingTaskId}`, { method: "PATCH", body: JSON.stringify(payload) });
    } else {
      await api("/tasks", { method: "POST", body: JSON.stringify(payload) });
    }
    closeGcalEventModal();
    await Promise.all([loadTasks(), loadDashboard()]);
  } catch (e) { alert(e.message); }
};

function drawTasks() {
  const fType = $("#t-filter-type").value;
  const fPrio = $("#t-filter-prio").value;
  const doneCount = allTasks.filter(t => t.completed).length;
  const pct = allTasks.length ? Math.round((doneCount / allTasks.length) * 100) : 0;
  $("#p-prog-label").textContent = `${doneCount} / ${allTasks.length} (${pct}%)`;
  $("#p-prog-bar").style.width = `${pct}%`;

  const visible = allTasks.filter(t =>
    (!fType || t.task_type === fType) &&
    (!fPrio || t.priority === fPrio)
  );

  if (!visible.length) {
    $("#tasks").innerHTML = `<p class="sub" style="margin:6px 0">No matching tasks yet. Click "+ Create" or click any hour on the calendar to add one.</p>`;
  } else {
    $("#tasks").innerHTML = visible.map(t => `
      <div class="row">
        <label style="display:flex;align-items:center;gap:10px;margin:0;color:var(--tx);font-size:14px;flex:1;cursor:pointer">
          <input type="checkbox" style="width:auto" data-id="${t.id}" ${t.completed ? "checked" : ""}>
          <div>
            <span style="${t.completed ? "text-decoration:line-through;color:var(--mu)" : "font-weight:600"}">${esc(t.title)}</span>
            <br><small class="up">${esc(t.subject_name || "General")} · ${esc((t.task_type || "study").toUpperCase())} ${t.due_date ? "· Due " + esc(t.due_date) : ""} ${t.start_time ? "· " + esc(t.start_time) : ""}</small>
          </div>
        </label>
        <span class="badge ${esc((t.priority || "Medium").toLowerCase())}">${esc(t.priority || "Medium")}</span>
        <button class="g sm" data-edit-task="${t.id}" type="button">Edit</button>
        <button class="g sm" data-del-task="${t.id}" type="button">Delete</button>
      </div>
    `).join("");

    $$("#tasks input[type=checkbox]").forEach(c => {
      c.onchange = async () => {
        await api(`/tasks/${c.dataset.id}`, { method: "PATCH", body: JSON.stringify({ completed: c.checked }) });
        await Promise.all([loadTasks(), loadDashboard()]);
      };
    });
    $$("[data-edit-task]").forEach(b => {
      b.onclick = () => {
        const t = allTasks.find(x => x.id === +b.dataset.editTask);
        if (t) openGcalEventModal(t);
      };
    });
    $$("[data-del-task]").forEach(b => {
      b.onclick = async () => {
        await api(`/tasks/${b.dataset.delTask}`, { method: "DELETE" });
        await Promise.all([loadTasks(), loadDashboard()]);
      };
    });
  }
  renderPlannerView();
  renderTimerTasks();
  checkTaskReminders(false);
}

$("#t-filter-type").onchange = drawTasks;
$("#t-filter-prio").onchange = drawTasks;

async function loadTasks() {
  allTasks = await api("/tasks");
  drawTasks();
}

// Generative AI Timetable Modal + Sidebar List
function renderSavedTimetablesList() {
  const el = $("#tt-saved-list");
  if (!el) return;
  if (!savedTimetables.length) {
    el.innerHTML = `<p class="up" style="font-size:12px;margin:0">No timetables yet. Click ✨ AI Timetable.</p>`;
    return;
  }
  el.innerHTML = savedTimetables.map(tt => `
    <div style="display:flex;gap:4px;margin-bottom:6px">
      <button class="g sm" data-pick-tt="${tt.id}" type="button" style="flex:1;justify-content:flex-start;text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;border-color:${latestTimetable && latestTimetable.id === tt.id ? "var(--ac)" : "var(--line)"}">${esc(tt.title)}</button>
    </div>
  `).join("");
  $$("[data-pick-tt]").forEach(b => {
    b.onclick = () => {
      const found = savedTimetables.find(x => x.id === +b.dataset.pickTt);
      if (found) {
        renderTimetable(found);
        renderPlannerView();
        $("#gcal-ai-modal").hidden = false;
      }
    };
  });
}

function renderTimetable(tt) {
  latestTimetable = tt;
  renderSavedTimetablesList();
  if (!tt || !tt.slots || !tt.slots.length) {
    $("#tt-output").innerHTML = "";
    $("#tt-actions").hidden = true;
    return;
  }
  $("#tt-actions").hidden = false;
  $("#tt-output").innerHTML = `
    <p class="sub" style="margin:0 0 8px"><b>${esc(tt.title)}</b> (${tt.slots.length} study blocks shown on your calendar in violet)</p>
    <table>
      <thead><tr><th>Day</th><th>Date</th><th>Time</th><th>Subject</th><th>Study Focus</th><th>Priority</th></tr></thead>
      <tbody>
        ${tt.slots.map(s => `
          <tr>
            <td>${esc(s.day || "—")}</td>
            <td>${esc(s.date || "—")}</td>
            <td>${esc(s.time || "—")}</td>
            <td>${esc(s.subject || "—")}</td>
            <td>${esc(s.topic || s.activity || "—")}</td>
            <td><span class="badge ${esc((s.priority || "Medium").toLowerCase())}">${esc(s.priority || "Medium")}</span></td>
          </tr>
        `).join("")}
      </tbody>
    </table>
  `;
}

async function loadTimetables() {
  savedTimetables = await api("/planner/timetables");
  if (savedTimetables.length) renderTimetable(savedTimetables[0]);
  else renderSavedTimetablesList();
  renderPlannerView();
}

function openAiTimetableModal() {
  $("#tt-start").value = plannerFocusDate;
  $("#tt-msg").textContent = "";
  $("#gcal-ai-modal").hidden = false;
}
$("#gcal-open-ai").onclick = openAiTimetableModal;
$("#gcal-side-ai").onclick = openAiTimetableModal;
$("#close-gcal-ai").onclick = () => { $("#gcal-ai-modal").hidden = true; };

$("#tt-gen").onclick = async () => {
  $("#tt-gen").disabled = true;
  $("#tt-msg").textContent = "Generating AI timetable…";
  try {
    const tt = await api("/planner/ai-timetable", {
      method: "POST",
      body: JSON.stringify({
        plan_type: $("#tt-type").value,
        start_date: $("#tt-start").value || plannerFocusDate,
        hours_per_day: parseInt($("#tt-hrs").value, 10) || 4,
        subjects: $("#tt-subjs").value.trim(),
        exam_notes: $("#tt-exam").value.trim()
      })
    });
    savedTimetables.unshift(tt);
    renderTimetable(tt);
    renderPlannerView();
    $("#tt-msg").textContent = "AI timetable ready and displayed on calendar!";
  } catch (e) {
    $("#tt-msg").textContent = e.message + " (Or use Smart Auto-Schedule)";
  } finally {
    $("#tt-gen").disabled = false;
  }
};

$("#tt-auto").onclick = async () => {
  const planType = $("#tt-type").value;
  const startStr = $("#tt-start").value || plannerFocusDate;
  const startDt = parseIsoDate(startStr);
  const hrs = Math.max(1, Math.min(12, parseInt($("#tt-hrs").value, 10) || 4));
  const rawSubjs = $("#tt-subjs").value.trim();
  const subjList = rawSubjs
    ? rawSubjs.split(",").map(s => s.trim()).filter(Boolean)
    : (subjects.length ? subjects.map(s => s.name) : ["Core Concepts", "Problem Practice", "Revision & Notes"]);
  const examNote = $("#tt-exam").value.trim();
  const windows = ["08:00-09:30", "10:00-11:30", "14:00-15:30", "16:30-18:00", "19:30-21:00", "21:15-22:15"];
  const blocksPerDay = Math.max(1, Math.min(windows.length, Math.ceil(hrs / 1.5)));
  const dayCount = planType === "daily" ? 1 : 7;
  const dayNames = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const slots = [];
  let idx = 0;

  for (let d = 0; d < dayCount; d++) {
    const dt = new Date(startDt.getFullYear(), startDt.getMonth(), startDt.getDate() + d);
    const iso = toIsoDate(dt);
    for (let b = 0; b < blocksPerDay; b++) {
      const subj = subjList[idx % subjList.length];
      const focus = b === 0 ? "Core concepts & summary" : (b === 1 ? "Practice problems & past questions" : "Active recall & flashcards");
      slots.push({
        day: dayNames[dt.getDay()],
        date: iso,
        time: windows[b],
        subject: subj,
        topic: examNote && idx % 3 === 0 ? `${focus} (${examNote.slice(0, 40)})` : focus,
        priority: b === 0 ? "High" : "Medium"
      });
      idx++;
    }
  }

  try {
    const tt = await api("/planner/timetables", {
      method: "POST",
      body: JSON.stringify({
        title: `Smart ${planType === "daily" ? "Daily" : "Weekly"} Study Plan (${startStr})`,
        plan_type: planType,
        start_date: startStr,
        slots
      })
    });
    savedTimetables.unshift(tt);
    renderTimetable(tt);
    renderPlannerView();
    $("#tt-msg").textContent = "Smart schedule created and overlaid on your calendar!";
  } catch (e) {
    $("#tt-msg").textContent = e.message;
  }
};

$("#tt-apply").onclick = async () => {
  if (!latestTimetable) return;
  $("#tt-apply").disabled = true;
  try {
    const res = await api(`/planner/timetables/${latestTimetable.id}/apply`, { method: "POST" });
    $("#tt-msg").textContent = `Added ${res.created.length} study events to your calendar!`;
    await Promise.all([loadTasks(), loadDashboard()]);
  } catch (e) {
    $("#tt-msg").textContent = e.message;
  } finally {
    $("#tt-apply").disabled = false;
  }
};

$("#tt-del-btn").onclick = async () => {
  if (!latestTimetable) return;
  await api(`/planner/timetables/${latestTimetable.id}`, { method: "DELETE" });
  latestTimetable = null;
  await loadTimetables();
};

$("#tt-pdf-btn").onclick = () => {
  if (!latestTimetable) return;
  downloadBinary(`/planner/pdf?view=${encodeURIComponent(latestTimetable.plan_type || "weekly")}&date=${encodeURIComponent(plannerFocusDate)}&timetable_id=${latestTimetable.id}`, `timetable_${latestTimetable.id}.pdf`);
};

$("#p-pdf-daily").onclick = () => {
  downloadBinary(`/planner/pdf?view=daily&date=${encodeURIComponent(plannerFocusDate)}`, `study_planner_daily_${plannerFocusDate}.pdf`);
};
$("#p-pdf-weekly").onclick = () => {
  downloadBinary(`/planner/pdf?view=weekly&date=${encodeURIComponent(plannerFocusDate)}`, `study_planner_weekly_${plannerFocusDate}.pdf`);
};

function checkTaskReminders(forceShow) {
  updateNotificationBadge();
  const notif = (currentUserProfile && currentUserProfile.notifications) || {};
  const remindersEnabled = notif["Study Reminders"] !== false;
  if (!remindersEnabled && !forceShow) return;

  const now = new Date();
  const today = todayIso();
  const dueSoon = allTasks.filter(t => !t.completed && (
    (t.reminder_at && new Date(t.reminder_at) <= now) ||
    (t.due_date === today)
  ));
  if (dueSoon.length) {
    $("#reminder-text").textContent = `⏰ Heads up! You have ${dueSoon.length} task(s) due right now, starting with "${dueSoon[0].title}".`;
    $("#reminder-banner").hidden = false;
  } else if (forceShow) {
    $("#reminder-text").textContent = "No overdue study reminders or deadlines due today.";
    $("#reminder-banner").hidden = false;
  }
}
$("#dismiss-reminder").onclick = () => { $("#reminder-banner").hidden = true; };

// ---------- Module 5: Smart Notes ----------
let curNoteIdx = 0;
let activeNoteAiTab = "summary";
let autoSaveTimer = null;

function getFilteredNotes() {
  const q = ($("#n-search").value || "").trim().toLowerCase();
  const fSubj = $("#n-filter-subj").value;
  const fPin = $("#n-filter-pin").checked;
  return notes.filter(n =>
    (!fSubj || String(n.subject_id || "") === fSubj) &&
    (!fPin || n.is_pinned) &&
    (!q || (n.title || "").toLowerCase().includes(q) || (n.content || "").toLowerCase().includes(q))
  );
}

function renderNoteAiView(note) {
  const box = $("#n-ai-view");
  if (!note) {
    box.textContent = "Select or save a note to use AI summarizer, explanation, key points, revision points, and flashcards.";
    return;
  }
  if (activeNoteAiTab === "summary") {
    box.textContent = note.ai_summary || "Click 'Summarize' to create a concise summary of this note.";
  } else if (activeNoteAiTab === "explanation") {
    box.textContent = note.ai_explanation || "Click 'Explain Simply' for an easy-to-understand explanation.";
  } else if (activeNoteAiTab === "key_points") {
    box.textContent = note.key_points || "Click 'Key Points' to extract key definitions and concepts.";
  } else if (activeNoteAiTab === "revision") {
    box.textContent = note.revision_points || "Click 'Revision Points' to generate quick exam revision points.";
  } else if (activeNoteAiTab === "flashcards") {
    const cards = note.flashcards || [];
    if (!cards.length) {
      box.textContent = "Click 'Flashcards' to generate interactive 3D Q&A flashcards for memorization.";
      return;
    }
    box.innerHTML = `<div class="grid g2">${cards.map((c, idx) => `
      <div class="fc-3d-wrap" data-fc="${idx}">
        <div class="fc-3d-inner">
          <div class="fc-3d-face">
            <div><span class="tag">Card ${idx + 1} · Question</span><div style="font-weight:700;margin-top:4px">${esc(c.question)}</div></div>
            <small class="up">Click to flip 3D card ↻</small>
          </div>
          <div class="fc-3d-face fc-3d-back">
            <div><span class="tag">Answer</span><div style="font-weight:600;margin-top:4px">${esc(c.answer)}</div></div>
            <small class="up">Click to flip back ↺</small>
          </div>
        </div>
      </div>
    `).join("")}</div>`;
    $$(".fc-3d-wrap").forEach(el => {
      el.onclick = () => el.classList.toggle("is-flipped");
    });
  }
}

function drawNotes() {
  const visible = getFilteredNotes();
  if (!visible.length) {
    $("#nl").innerHTML = `<p class="sub" style="margin:4px">No notes match. Create a new note!</p>`;
    if (!notes.length) {
      $("#nt").value = "";
      $("#nb").value = "";
      $("#n-subj").value = "";
      renderNoteAiView(null);
    }
    return;
  }
  const activeNote = notes[curNoteIdx] || visible[0];
  if (!visible.some(v => v.id === activeNote.id)) {
    curNoteIdx = notes.indexOf(visible[0]);
  }
  const current = notes[curNoteIdx];

  $("#nl").innerHTML = visible.map(n => `
    <button class="${current && n.id === current.id ? "on" : ""}" data-nid="${n.id ?? "draft"}" type="button">
      ${n.is_pinned ? "📌 " : ""}${esc(n.title)}
      <small>${esc(n.subject_name || "General")} · ${esc((n.content || "").slice(0, 36))}</small>
    </button>
  `).join("");

  $$("#nl button").forEach(b => {
    b.onclick = () => {
      const idVal = b.dataset.nid === "draft" ? null : +b.dataset.nid;
      curNoteIdx = Math.max(0, notes.findIndex(x => x.id === idVal));
      drawNotes();
      $("#nmsg").textContent = "";
    };
  });

  if (current) {
    $("#nt").value = current.title || "";
    $("#nb").value = current.content || "";
    $("#n-subj").value = current.subject_id || "";
    $("#npin").textContent = current.is_pinned ? "📌 Pinned" : "📌 Pin";
    renderNoteAiView(current);
  }
}

async function loadNotes() {
  notes = await api("/notes");
  if (curNoteIdx >= notes.length) curNoteIdx = 0;
  drawNotes();
}

$("#n-search").oninput = drawNotes;
$("#n-filter-subj").onchange = drawNotes;
$("#n-filter-pin").onchange = drawNotes;

$("#nnew").onclick = () => {
  notes.unshift({ id: null, title: "Untitled Note", content: "", subject_id: null, is_pinned: false, flashcards: [] });
  curNoteIdx = 0;
  drawNotes();
  $("#nt").select();
  $("#nmsg").textContent = "Draft ready — start typing to auto-save.";
};

async function saveCurrentNote(silent = false) {
  const title = ($("#nt").value || "").trim() || "Untitled Note";
  const content = $("#nb").value || "";
  const subject_id = $("#n-subj").value ? +$("#n-subj").value : null;
  const current = notes[curNoteIdx];
  if (current && current.id) {
    const updated = await api(`/notes/${current.id}`, {
      method: "PATCH",
      body: JSON.stringify({ title, content, subject_id })
    });
    notes[curNoteIdx] = updated;
  } else {
    const created = await api("/notes", {
      method: "POST",
      body: JSON.stringify({ title, content, subject_id })
    });
    if (current && !current.id) notes[curNoteIdx] = created;
    else { notes.unshift(created); curNoteIdx = 0; }
  }
  drawNotes();
  $("#nmsg").textContent = silent ? "Auto-saved ✓" : "Saved ✓";
  loadDashboard();
}

function scheduleAutoSave() {
  $("#nmsg").textContent = "Unsaved changes…";
  clearTimeout(autoSaveTimer);
  autoSaveTimer = setTimeout(() => {
    saveCurrentNote(true).catch(e => { $("#nmsg").textContent = e.message; });
  }, 1200);
}
$("#nt").oninput = scheduleAutoSave;
$("#nb").oninput = scheduleAutoSave;
$("#n-subj").onchange = scheduleAutoSave;

$("#nsave").onclick = () => saveCurrentNote(false).catch(e => { $("#nmsg").textContent = e.message; });

$("#npin").onclick = async () => {
  const current = notes[curNoteIdx];
  if (!current || !current.id) await saveCurrentNote(true);
  const note = notes[curNoteIdx];
  const updated = await api(`/notes/${note.id}`, {
    method: "PATCH",
    body: JSON.stringify({ is_pinned: !note.is_pinned })
  });
  notes[curNoteIdx] = updated;
  await loadNotes();
};

$("#ndel").onclick = async () => {
  const current = notes[curNoteIdx];
  if (!current) return;
  if (!current.id) {
    notes.splice(curNoteIdx, 1);
    curNoteIdx = 0;
    drawNotes();
    return;
  }
  await api(`/notes/${current.id}`, { method: "DELETE" });
  await loadNotes();
  await loadDashboard();
  $("#nmsg").textContent = "Note deleted.";
};

$("#ngen").onclick = async () => {
  const topic = ($("#nt").value || "").trim() || "Study Topic";
  $("#ngen").disabled = true;
  $("#nmsg").textContent = "Generating notes with AI…";
  try {
    const d = await api("/notes/generate", { method: "POST", body: JSON.stringify({ topic }) });
    if (!notes.length) notes.unshift({ id: null, title: d.title, content: d.content, flashcards: [] });
    $("#nt").value = d.title;
    $("#nb").value = d.content;
    await saveCurrentNote(false);
    $("#nmsg").textContent = "AI notes generated and saved.";
  } catch (e) {
    $("#nmsg").textContent = e.message;
  } finally {
    $("#ngen").disabled = false;
  }
};

$$("[data-ntab]").forEach(c => {
  c.onclick = () => {
    $$("[data-ntab]").forEach(x => x.classList.remove("on"));
    c.classList.add("on");
    activeNoteAiTab = c.dataset.ntab;
    renderNoteAiView(notes[curNoteIdx]);
  };
});

$$("[data-nai]").forEach(btn => {
  btn.onclick = async () => {
    const action = btn.dataset.nai;
    if (!notes[curNoteIdx] || !notes[curNoteIdx].id) {
      await saveCurrentNote(true);
    }
    const current = notes[curNoteIdx];
    if (!current || !current.id) return;
    btn.disabled = true;
    $("#nmsg").textContent = "Running AI note tool…";
    try {
      const updated = await api(`/notes/${current.id}/ai-process`, {
        method: "POST",
        body: JSON.stringify({ action, content: $("#nb").value })
      });
      notes[curNoteIdx] = updated;
      const tabMap = { summarize: "summary", explain: "explanation", key_points: "key_points", revision: "revision", flashcards: "flashcards" };
      if (tabMap[action]) {
        activeNoteAiTab = tabMap[action];
        $$("[data-ntab]").forEach(x => x.classList.toggle("on", x.dataset.ntab === activeNoteAiTab));
      }
      drawNotes();
      $("#nmsg").textContent = "AI study material updated ✓";
    } catch (e) {
      $("#nmsg").textContent = e.message;
    } finally {
      btn.disabled = false;
    }
  };
});

$("#n-pdf-all").onclick = async () => {
  if (!notes[curNoteIdx] || !notes[curNoteIdx].id) await saveCurrentNote(true);
  const current = notes[curNoteIdx];
  if (current && current.id) downloadBinary(`/notes/${current.id}/pdf?section=all`, `note_${current.id}_full.pdf`);
};
$("#n-pdf-rev").onclick = async () => {
  if (!notes[curNoteIdx] || !notes[curNoteIdx].id) await saveCurrentNote(true);
  const current = notes[curNoteIdx];
  if (current && current.id) downloadBinary(`/notes/${current.id}/pdf?section=revision`, `note_${current.id}_revision.pdf`);
};

// ---------- Module 6: Focus Timer ----------
let focusMins = 25;
let shortBreakMins = 5;
let longBreakMins = 15;
let longBreakInterval = 4;
let focusRoundsDone = 0;

let mins = 25;
let left = 1500;
let currentSessionType = "focus";
let iv = null;

function paintTimer() {
  const m = Math.floor(left / 60);
  const s = left % 60;
  $("#tm").textContent = String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
  const total = Math.max(1, mins * 60);
  $("#ring").style.strokeDashoffset = 326.7 * (1 - left / total);
}

function stopTimer() {
  clearInterval(iv);
  iv = null;
  $("#tgoBtn").textContent = "Start Session";
}

function selectTimerPreset(type, minutes) {
  currentSessionType = type;
  mins = Math.max(1, minutes);
  stopTimer();
  left = mins * 60;
  paintTimer();
  $$("#timer .chip").forEach(x => x.classList.toggle("on", x.dataset.ftype === type));
}

function applyTimerPreferences(u) {
  focusMins = u.focus_mins || 25;
  shortBreakMins = u.short_break_mins || 5;
  longBreakMins = u.long_break_mins || 15;
  longBreakInterval = u.long_break_interval || 4;
  $("#chip-focus").dataset.m = focusMins;
  $("#chip-focus").textContent = `Focus ${focusMins}m`;
  $("#chip-short").dataset.m = shortBreakMins;
  $("#chip-short").textContent = `Short Break ${shortBreakMins}m`;
  $("#chip-long").dataset.m = longBreakMins;
  $("#chip-long").textContent = `Long Break ${longBreakMins}m`;
  if (!iv) selectTimerPreset("focus", focusMins);
}

async function saveFocusMinutes(minutesToSave, sessionType = currentSessionType) {
  try {
    await api("/focus/sessions", {
      method: "POST",
      body: JSON.stringify({
        minutes: minutesToSave,
        session_type: sessionType,
        subject_id: $("#f-subj").value ? +$("#f-subj").value : null,
        task_id: $("#f-task").value ? +$("#f-task").value : null,
        completed: true
      })
    });
    await Promise.all([loadFocusSessions(), loadDashboard()]);
  } catch (e) {
    $("#tlog").textContent = e.message;
  }
}

async function loadFocusSessions() {
  const d = await api("/focus/sessions");
  const goal = d.daily_goal_mins || 120;
  const pct = Math.min(100, Math.round(((d.today_minutes || 0) / goal) * 100));
  $("#f-goal-label").textContent = `${d.today_minutes} / ${goal} mins today`;
  $("#f-goal-pct").textContent = `${pct}%`;
  $("#f-goal-bar").style.width = `${pct}%`;
  $("#tlog").textContent = `Completed focus sessions: ${d.completed_focus_count} · Today: ${d.today_minutes} mins · Total: ${d.total_minutes} mins`;

  const sessions = d.sessions || [];
  $("#f-history").innerHTML = sessions.length
    ? `<table>
        <thead><tr><th>Time</th><th>Type</th><th>Duration</th><th>Subject</th><th>Task</th></tr></thead>
        <tbody>
          ${sessions.slice(0, 20).map(s => `
            <tr>
              <td>${esc((s.created_at || "").replace("T", " ").slice(0, 16))}</td>
              <td>${esc((s.session_type || "focus").replace("_", " "))}</td>
              <td>${s.minutes} mins</td>
              <td>${esc(s.subject_name || "—")}</td>
              <td>${esc(s.task_title || "—")}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>`
    : `<p class="sub" style="margin:0">No study sessions recorded yet.</p>`;

  renderWeeklyBars(d.weekly_focus || []);
}

function renderTimerTasks() {
  const open = allTasks.filter(t => !t.completed);
  const sel = $("#f-task");
  const prev = sel.value;
  sel.innerHTML = `<option value="">No task linked</option>` + open.map(t => `<option value="${t.id}">${esc(t.title)}</option>`).join("");
  if (prev) sel.value = prev;

  if (!open.length) {
    $("#tt").innerHTML = `<p class="sub" style="margin:0">No pending tasks. Add tasks in Smart Study Planner.</p>`;
    return;
  }
  $("#tt").innerHTML = open.map(t => `
    <label class="row" style="margin:0;color:var(--tx);font-size:14px;cursor:pointer">
      <input type="checkbox" style="width:auto" data-timer-task="${t.id}">
      <span>${esc(t.title)}</span>
    </label>
  `).join("");
  $$("[data-timer-task]").forEach(c => {
    c.onchange = async () => {
      await api(`/tasks/${c.dataset.timerTask}`, { method: "PATCH", body: JSON.stringify({ completed: c.checked }) });
      await Promise.all([loadTasks(), loadDashboard()]);
    };
  });
}

$("#tgoBtn").onclick = () => {
  if (iv) { stopTimer(); return; }
  $("#tgoBtn").textContent = "Pause";
  iv = setInterval(async () => {
    left--;
    paintTimer();
    if (left <= 0) {
      stopTimer();
      await saveFocusMinutes(mins, currentSessionType);
      if ($("#f-autocycle").checked) {
        if (currentSessionType === "focus") {
          focusRoundsDone += 1;
          if (focusRoundsDone % longBreakInterval === 0) selectTimerPreset("long_break", longBreakMins);
          else selectTimerPreset("short_break", shortBreakMins);
        } else {
          selectTimerPreset("focus", focusMins);
        }
      } else {
        $("#tm").textContent = "Done";
      }
    }
  }, 1000);
};

$("#trst").onclick = () => { stopTimer(); left = mins * 60; paintTimer(); };
$("#tsave").onclick = () => {
  const elapsed = Math.max(1, Math.round((mins * 60 - left) / 60) || mins);
  saveFocusMinutes(elapsed, currentSessionType);
};
$$("#timer .chip").forEach(c => {
  c.onclick = () => selectTimerPreset(c.dataset.ftype, +c.dataset.m);
});
$("#f-set-custom").onclick = () => {
  const custom = parseInt($("#f-custom-mins").value, 10);
  if (!custom || custom < 1 || custom > 180) return alert("Enter custom minutes between 1 and 180.");
  currentSessionType = "focus";
  mins = custom;
  stopTimer();
  left = mins * 60;
  paintTimer();
  $$("#timer .chip").forEach(x => x.classList.remove("on"));
};
$("#f-pdf").onclick = () => {
  const rng = $("#f-pdf-range").value || "week";
  downloadBinary(`/focus/report/pdf?range=${encodeURIComponent(rng)}`, `focus_report_${rng}.pdf`);
};
paintTimer();

// ---------- Module 7: My Resources ----------
let resCat = "All";
let resFormMode = "file";
let editingResourceId = null;

function setResourceFormMode(mode) {
  resFormMode = mode;
  $("#r-tab-file").classList.toggle("on", mode === "file");
  $("#r-tab-link").classList.toggle("on", mode === "link");
  $("#r-file-fields").hidden = mode !== "file";
  $("#r-link-fields").hidden = mode !== "link";
}
$("#r-tab-file").onclick = () => setResourceFormMode("file");
$("#r-tab-link").onclick = () => setResourceFormMode("link");

function drawResources() {
  const q = $("#rs").value.trim().toLowerCase();
  const fSubj = $("#r-filter-subj").value;
  const cats = ["All", ...new Set(resources.map(r => r.subject_name || r.category || "General"))];
  if (!cats.includes(resCat)) resCat = "All";
  $("#rc").innerHTML = cats.map(c => `<span class="chip ${c === resCat ? "on" : ""}" data-c="${esc(c)}">${esc(c)}</span>`).join("");
  $$("#rc .chip").forEach(c => {
    c.onclick = () => { resCat = c.dataset.c; drawResources(); };
  });

  const f = resources.filter(r => {
    const label = r.subject_name || r.category || "General";
    return (resCat === "All" || label === resCat) &&
      (!fSubj || String(r.subject_id || "") === fSubj) &&
      (!q || (r.title || "").toLowerCase().includes(q) || (r.kind || "").toLowerCase().includes(q) || (r.file_name || "").toLowerCase().includes(q));
  });

  $("#rg").innerHTML = f.length
    ? f.map(r => {
      const href = safeUrl(r.url);
      return `<div class="card tilt-3d" data-tilt-max="6">
        <div class="flex-between" style="margin-bottom:4px">
          <span class="tag">${esc(r.kind || "Link")}</span>
          <small class="up">${esc(r.subject_name || r.category || "General")}</small>
        </div>
        <h2 style="margin-bottom:4px">${href ? `<a href="${esc(href)}" target="_blank" rel="noopener noreferrer" style="color:var(--tx)">${esc(r.title)}</a>` : esc(r.title)}</h2>
        <small class="up" style="display:block;margin-bottom:10px">${r.file_name ? esc(r.file_name) : (href ? esc(href) : "Saved study item")}</small>
        <div class="flex-gap">
          ${r.has_file ? `<button class="g sm" data-rprev="${r.id}" type="button">Preview</button><button class="g sm" data-rdown="${r.id}" type="button">Download</button>` : ""}
          <button class="t sm" data-rsum="${r.id}" type="button">AI Summary</button>
          ${r.ai_summary ? `<button class="g sm" data-rpdf="${r.id}" type="button">Summary PDF</button>` : ""}
          <button class="g sm" data-rdel="${r.id}" type="button">Delete</button>
        </div>
      </div>`;
    }).join("")
    : `<p class="sub">No resources match. Upload a PDF/document or save a learning link.</p>`;
  window.Hrdaya3D?.bindTilt($("#rg"));

  $$("[data-rprev]").forEach(b => {
    b.onclick = async () => {
      const r = resources.find(x => x.id === +b.dataset.rprev);
      if (!r) return;
      try {
        const { blob } = await fetchBlob(`/resources/${r.id}/file?download=0`);
        $("#res-modal-title").textContent = r.title;
        if ((r.mime_type || "").includes("pdf") || (r.file_name || "").toLowerCase().endsWith(".pdf")) {
          const url = URL.createObjectURL(blob);
          $("#res-modal-body").innerHTML = `<iframe src="${url}" style="width:100%;height:70vh;border:0;border-radius:8px"></iframe>`;
        } else {
          const txt = await blob.text();
          $("#res-modal-body").innerHTML = `<pre style="white-space:pre-wrap;max-height:70vh;overflow:auto">${esc(txt.slice(0, 30000))}</pre>`;
        }
        $("#res-modal").hidden = false;
      } catch (e) { alert(e.message); }
    };
  });

  $$("[data-rdown]").forEach(b => {
    b.onclick = () => {
      const r = resources.find(x => x.id === +b.dataset.rdown);
      downloadBinary(`/resources/${b.dataset.rdown}/file?download=1`, r ? r.file_name : "resource");
    };
  });

  $$("[data-rsum]").forEach(b => {
    b.onclick = async () => {
      b.disabled = true;
      b.textContent = "Summarizing…";
      try {
        const updated = await api(`/resources/${b.dataset.rsum}/summarize`, { method: "POST" });
        await loadResources();
        $("#res-modal-title").textContent = `AI Summary: ${updated.title}`;
        $("#res-modal-body").innerHTML = `
          <div style="white-space:pre-wrap;margin-bottom:14px">${esc(updated.ai_summary)}</div>
          <button class="t sm" id="modal-res-pdf" type="button">⬇ Download Summary PDF</button>
        `;
        $("#modal-res-pdf").onclick = () => downloadBinary(`/resources/${updated.id}/summary/pdf`, `resource_summary_${updated.id}.pdf`);
        $("#res-modal").hidden = false;
      } catch (e) {
        alert(e.message);
      } finally {
        b.disabled = false;
        b.textContent = "AI Summary";
      }
    };
  });

  $$("[data-rpdf]").forEach(b => {
    b.onclick = () => downloadBinary(`/resources/${b.dataset.rpdf}/summary/pdf`, `resource_summary_${b.dataset.rpdf}.pdf`);
  });

  $$("[data-rdel]").forEach(b => {
    b.onclick = async () => {
      await api(`/resources/${b.dataset.rdel}`, { method: "DELETE" });
      await loadResources();
      await loadDashboard();
    };
  });
}

$("#close-res-modal").onclick = () => {
  $("#res-modal").hidden = true;
  $("#res-modal-body").innerHTML = "";
};

async function loadResources() {
  resources = await api("/resources");
  drawResources();
}

$("#rs").oninput = drawResources;
$("#r-filter-subj").onchange = drawResources;
$("#radd").onclick = () => {
  editingResourceId = null;
  $("#rf-title").value = "";
  $("#rf-cat").value = "General";
  $("#rf-url").value = "";
  $("#rf-file").value = "";
  $("#rf-msg").textContent = "";
  setResourceFormMode("file");
  $("#rform").hidden = !$("#rform").hidden;
};
$("#rf-cancel").onclick = () => { $("#rform").hidden = true; };

$("#rf-save").onclick = async () => {
  $("#rf-msg").textContent = "";
  try {
    if (resFormMode === "file") {
      const file = $("#rf-file").files[0];
      if (!file) return alert("Choose a file to upload.");
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", $("#rf-title").value.trim() || file.name);
      if ($("#rf-subj").value) fd.append("subject_id", $("#rf-subj").value);
      await api("/resources", { method: "POST", body: fd });
    } else {
      await api("/resources", {
        method: "POST",
        body: JSON.stringify({
          title: $("#rf-title").value.trim(),
          subject_id: $("#rf-subj").value ? +$("#rf-subj").value : null,
          category: $("#rf-cat").value.trim() || "General",
          kind: $("#rf-kind").value,
          url: $("#rf-url").value.trim()
        })
      });
    }
    $("#rform").hidden = true;
    await Promise.all([loadResources(), loadDashboard()]);
  } catch (e) {
    $("#rf-msg").textContent = e.message;
  }
};

// ---------- Module 8: Career Guidance ----------
const roadColors = ["#60a5fa", "#22d3ee", "#a78bfa", "#fb923c", "#34d399"];

function renderCareerPlan(plan) {
  $("#cgoal").value = plan.target_role || "";
  $("#cint").value = plan.interests || "";
  $("#cskills").value = plan.skills || "";

  const paths = plan.career_paths || [];
  $("#c-paths").innerHTML = paths.length
    ? paths.map(p => `
      <div class="row">
        <div class="ic">💼</div>
        <div><b>${esc(p.role)}</b> <span class="tag">${esc(p.fit || "Match")}</span><br><small class="up">${esc(p.reason || "")}</small></div>
      </div>
    `).join("")
    : `<p class="sub" style="margin:0">Enter your goal, interests, and skills above to receive career path recommendations.</p>`;

  const gaps = plan.skill_gaps || [];
  $("#sk").innerHTML = gaps.length
    ? gaps.map(g => {
      const pct = Math.max(0, Math.min(100, parseInt(g.readiness, 10) || 0));
      return `<div style="margin-bottom:12px">
        <div class="flex-between"><span>${esc(g.skill)}</span><b>${pct}%</b></div>
        <div class="bar"><span style="width:${pct}%;background:var(--ac2)"></span></div>
        ${g.action ? `<small class="up">${esc(g.action)}</small>` : ""}
      </div>`;
    }).join("")
    : `<p class="sub" style="margin:0">Skill assessment results will appear here.</p>`;

  const roadmap = plan.roadmap || [];
  $("#road").innerHTML = roadmap.length
    ? roadmap.map((n, i) => `
      ${i ? "<span class='up'>›</span>" : ""}
      <div class="node" style="--c:${roadColors[i % roadColors.length]}">${esc(n.title)}<small>${esc(n.detail)}</small></div>
    `).join("")
    : `<p class="sub" style="margin:0">Generate a career roadmap to view your step-by-step learning plan.</p>`;

  $("#crec").textContent = plan.recommendations || "";

  const projs = plan.projects || [];
  $("#c-projects").innerHTML = projs.length
    ? projs.map(p => `<div class="row"><div class="ic">🛠</div><div><b>${esc(p.title || p)}</b><br><small class="up">${esc(p.description || "")}</small></div></div>`).join("")
    : `<p class="sub" style="margin:0">Practical project ideas will appear after generating a plan.</p>`;

  const certs = plan.certifications || [];
  $("#c-certs").innerHTML = certs.length
    ? certs.map(c => `<div class="row"><div class="ic">🏅</div><div><b>${esc(c.name || c)}</b><br><small class="up">${esc(c.provider || "")}</small></div></div>`).join("")
    : `<p class="sub" style="margin:0">Certification suggestions will appear after generating a plan.</p>`;

  if (plan.resume_feedback) $("#rsmo").textContent = plan.resume_feedback;

  const iqas = plan.interview_qa || [];
  $("#c-interview").innerHTML = iqas.length
    ? iqas.map(q => `
      <div style="padding:10px 0;border-bottom:1px solid var(--line)">
        <span class="tag">${esc(q.category || "Technical")}</span>
        <p style="font-weight:600;margin-bottom:4px">${esc(q.question)}</p>
        <small class="up">${esc(q.tip || "")}</small>
      </div>
    `).join("")
    : `<p class="sub" style="margin:0">Click "Generate Interview Prep (Tech & HR)" above to practice common interview questions.</p>`;
}

async function loadCareerPlan() {
  const plan = await api("/career/plan");
  renderCareerPlan(plan);
}

$("#cbtn").onclick = async () => {
  $("#cbtn").disabled = true;
  $("#crec-status").textContent = "Generating personalized career plan…";
  try {
    const plan = await api("/career/recommend", {
      method: "POST",
      body: JSON.stringify({
        goal: $("#cgoal").value.trim(),
        interests: $("#cint").value.trim(),
        skills: $("#cskills").value.trim()
      })
    });
    renderCareerPlan(plan);
    $("#crec-status").textContent = "Career plan updated & saved ✓";
  } catch (e) {
    $("#crec-status").textContent = e.message;
  } finally {
    $("#cbtn").disabled = false;
  }
};

$("#c-int-btn").onclick = async () => {
  $("#c-int-btn").disabled = true;
  $("#crec-status").textContent = "Generating Technical & HR interview questions…";
  try {
    await api("/career/interview-prep", {
      method: "POST",
      body: JSON.stringify({
        target_role: $("#cgoal").value.trim(),
        skills: $("#cskills").value.trim()
      })
    });
    await loadCareerPlan();
    $("#crec-status").textContent = "Interview prep ready ✓";
  } catch (e) {
    $("#crec-status").textContent = e.message;
  } finally {
    $("#c-int-btn").disabled = false;
  }
};

$("#rsm").onclick = async () => {
  const resume_text = $("#rtxt").value.trim();
  if (!resume_text) { $("#rsmo").textContent = "Paste your resume text above first."; return; }
  $("#rsm").disabled = true;
  $("#rsmo").textContent = "Reviewing resume with AI…";
  try {
    const d = await api("/career/resume-review", {
      method: "POST",
      body: JSON.stringify({ resume_text, target_role: $("#cgoal").value.trim() })
    });
    $("#rsmo").textContent = d.feedback;
  } catch (e) {
    $("#rsmo").textContent = e.message;
  } finally {
    $("#rsm").disabled = false;
  }
};

$("#career-pdf").onclick = () => downloadBinary("/career/pdf", "career_guidance_plan.pdf");

// ---------- Module 9: Settings ----------
const notifLabels = [
  "Study Reminders",
  "Deadline Alerts",
  "Focus Session End",
  "Weekly Progress Summary"
];

function renderNotifications(saved = {}) {
  $("#nf").innerHTML = notifLabels.map(n => `
    <label class="sw" style="margin:0;color:var(--tx);font-size:14px">
      ${esc(n)}
      <input type="checkbox" data-notif="${esc(n)}" ${saved[n] ?? true ? "checked" : ""}>
    </label>
  `).join("");
}

async function loadSessions() {
  const list = await api("/auth/sessions");
  $("#session-list").innerHTML = list.length
    ? list.map(s => `
      <div class="row">
        <div class="ic">💻</div>
        <div>
          <b>${s.is_current ? "Current Session" : "Active Session"}</b>
          <br><small class="up">${esc((s.user_agent || "Browser").slice(0, 60))} · ${esc(s.ip_address || "")}</small>
        </div>
        ${s.is_current ? `<span class="st done">Active now</span>` : `<button class="g sm st" data-rev-sess="${s.id}" type="button">Revoke</button>`}
      </div>
    `).join("")
    : `<p class="sub" style="margin:0">No active sessions found.</p>`;

  $$("[data-rev-sess]").forEach(b => {
    b.onclick = async () => {
      await api(`/auth/sessions/${b.dataset.revSess}`, { method: "DELETE" });
      await loadSessions();
    };
  });
}

async function loadProfile() {
  const u = await api("/auth/me");
  currentUserProfile = u;
  sessionStorage.setItem("sb_user", JSON.stringify(u));
  applyTheme(u.theme, u.theme_accent);
  applyTimerPreferences(u);
  updateGreeting(u.name);

  $("#pn").value = u.name || "";
  $("#pe").value = u.email || "";
  $("#pc").value = u.course || "";
  $("#pb").value = u.bio || "";
  $("#set-accent").value = u.theme_accent || "indigo";
  $("#set-goal").value = u.daily_study_goal_mins || 120;
  $("#set-focus").value = u.focus_mins || 25;
  $("#set-sbreak").value = u.short_break_mins || 5;
  $("#set-lbreak").value = u.long_break_mins || 15;
  $("#pbanner").textContent = u.course ? `${u.name} · ${u.course}` : u.name;
  renderNotifications(u.notifications || {});

  if (!u.has_password) {
    $("#del-confirm-label").textContent = "Type DELETE to permanently delete your Google account data";
    $("#del-confirm").type = "text";
    $("#del-confirm").placeholder = "Type DELETE";
  }
}

$("#set-accent").onchange = () => applyTheme("light", $("#set-accent").value);

$("#psv").onclick = async () => {
  const notifications = {};
  $$("#nf input[data-notif]").forEach(c => { notifications[c.dataset.notif] = c.checked; });
  try {
    const u = await api("/auth/me", {
      method: "PATCH",
      body: JSON.stringify({
        name: $("#pn").value.trim(),
        email: $("#pe").value.trim(),
        course: $("#pc").value.trim(),
        bio: $("#pb").value.trim(),
        theme: "light",
        theme_accent: $("#set-accent").value,
        daily_study_goal_mins: parseInt($("#set-goal").value, 10) || 120,
        focus_mins: parseInt($("#set-focus").value, 10) || 25,
        short_break_mins: parseInt($("#set-sbreak").value, 10) || 5,
        long_break_mins: parseInt($("#set-lbreak").value, 10) || 15,
        notifications
      })
    });
    currentUserProfile = u;
    sessionStorage.setItem("sb_user", JSON.stringify(u));
    applyTheme(u.theme, u.theme_accent);
    applyTimerPreferences(u);
    updateGreeting(u.name);
    $("#pbanner").textContent = u.course ? `${u.name} · ${u.course}` : u.name;
    $("#pm").textContent = "Account & preferences saved ✓";
    await Promise.all([loadFocusSessions(), loadDashboard()]);
  } catch (e) {
    $("#pm").textContent = e.message;
  }
};

$("#cp-btn").onclick = async () => {
  const cur = $("#cp-cur").value;
  const nw = $("#cp-new").value;
  const con = $("#cp-con").value;
  if (nw !== con) { $("#cp-msg").textContent = "New passwords do not match."; return; }
  try {
    const d = await api("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: cur, new_password: nw })
    });
    $("#cp-cur").value = "";
    $("#cp-new").value = "";
    $("#cp-con").value = "";
    $("#cp-msg").textContent = d.message;
  } catch (e) {
    $("#cp-msg").textContent = e.message;
  }
};

$("#refresh-sessions").onclick = () => loadSessions().catch(e => alert(e.message));

$("#del-account-btn").onclick = async () => {
  const val = $("#del-confirm").value;
  if (!val) { $("#del-msg").textContent = "Enter confirmation first."; return; }
  if (!confirm("Are you sure? This permanently deletes your account and all MySQL study data.")) return;
  try {
    const body = currentUserProfile && !currentUserProfile.has_password
      ? { confirm: val }
      : { password: val };
    await api("/auth/account", { method: "DELETE", body: JSON.stringify(body) });
    clearSessionAndRedirect();
  } catch (e) {
    $("#del-msg").textContent = e.message;
  }
};

async function performLogout() {
  try { await api("/auth/logout", { method: "POST" }); } catch (e) { }
  clearSessionAndRedirect();
}
$("#out").onclick = performLogout;
$("#settings-out").onclick = performLogout;

// Initial load
Promise.all([
  loadProfile(),
  loadSubjects(),
  loadDashboard(),
  loadChatSessions(),
  loadTasks(),
  loadTimetables(),
  loadNotes(),
  loadFocusSessions(),
  loadResources(),
  loadCareerPlan(),
  loadSessions()
]).catch(() => { });
