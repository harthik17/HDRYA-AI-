const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const API = window.getHrdayaApiBase();

function getStoredToken() {
  return sessionStorage.getItem("sb_token") || localStorage.getItem("sb_token");
}

async function readJsonSafe(res) {
  const text = await res.text();
  try {
    return JSON.parse(text);
  } catch (_err) {
    const snippet = text.replace(/<[^>]+>/g, " ").trim().slice(0, 140);
    throw new Error(snippet ? `Server error (${res.status}): ${snippet}` : `Server error (${res.status}).`);
  }
}

document.documentElement.dataset.theme = "light";
localStorage.setItem("sb_theme", "light");

// 3D Card Flip (Login <-> Registration)
const flipCard = $("#flip-card");
$("#flip-to-signup").onclick = () => {
  flipCard.classList.add("is-flipped");
  $("#login-err").textContent = "";
};
$("#flip-to-login").onclick = () => {
  flipCard.classList.remove("is-flipped");
  $("#reg-err").textContent = "";
};

// Animated Password Visibility Toggles
$$(".eye-btn").forEach(btn => {
  btn.onclick = () => {
    const inp = $(btn.dataset.eye);
    if (!inp) return;
    const isPw = inp.type === "password";
    inp.type = isPw ? "text" : "password";
    btn.textContent = isPw ? "🙈" : "👁";
  };
});

function completeAuth(data, remember = false) {
  const userJson = JSON.stringify(data.user);
  sessionStorage.setItem("sb_token", data.access_token);
  sessionStorage.setItem("sb_user", userJson);
  if (remember) {
    localStorage.setItem("sb_token", data.access_token);
    localStorage.setItem("sb_user", userJson);
  } else {
    localStorage.removeItem("sb_token");
    localStorage.removeItem("sb_user");
  }
  if (data.user && data.user.theme) {
    localStorage.setItem("sb_theme", data.user.theme);
    localStorage.setItem("sb_accent", data.user.theme_accent || "indigo");
  }
  if (window.Hrdaya3D) window.Hrdaya3D.navigateWithZoom("dashboard.html");
  else window.location.href = "dashboard.html";
}

function setLoading(btnSel, spinSel, txtSel, loading, label) {
  const btn = $(btnSel);
  const spin = $(spinSel);
  const txt = $(txtSel);
  if (btn) btn.disabled = loading;
  if (spin) spin.hidden = !loading;
  if (txt && label) txt.textContent = label;
}

// Login Submit
$("#login-form").onsubmit = async e => {
  e.preventDefault();
  const errEl = $("#login-err");
  errEl.textContent = "";
  const email = $("#login-email").value.trim().toLowerCase();
  const password = $("#login-pass").value;
  const remember = $("#remember-me").checked;

  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) || !password) {
    errEl.textContent = "Enter a valid email and password.";
    window.Hrdaya3D?.triggerShake(flipCard);
    return;
  }

  setLoading("#login-btn", "#login-spin", "#login-btn-txt", true, "Signing in…");
  try {
    const r = await fetch(API + "/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password })
    });
    const data = await readJsonSafe(r);
    if (!r.ok) throw new Error(data.error || "Login failed.");
    completeAuth(data, remember);
  } catch (err) {
    errEl.textContent = err.message;
    window.Hrdaya3D?.triggerShake(flipCard);
  } finally {
    setLoading("#login-btn", "#login-spin", "#login-btn-txt", false, "Log in");
  }
};

// Registration Submit
$("#reg-form").onsubmit = async e => {
  e.preventDefault();
  const errEl = $("#reg-err");
  errEl.textContent = "";
  const name = $("#reg-name").value.trim();
  const email = $("#reg-email").value.trim().toLowerCase();
  const password = $("#reg-pass").value;
  const confirm = $("#reg-confirm").value;

  if (name.length < 2) {
    errEl.textContent = "Enter your full name (at least 2 characters).";
    window.Hrdaya3D?.triggerShake(flipCard);
    return;
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    errEl.textContent = "Enter a valid email address.";
    window.Hrdaya3D?.triggerShake(flipCard);
    return;
  }
  if (password.length < 8 || !/[a-z]/i.test(password) || !/\d/.test(password)) {
    errEl.textContent = "Password must be 8+ characters with a letter and number.";
    window.Hrdaya3D?.triggerShake(flipCard);
    return;
  }
  if (password !== confirm) {
    errEl.textContent = "Passwords do not match.";
    window.Hrdaya3D?.triggerShake(flipCard);
    return;
  }

  setLoading("#reg-btn", "#reg-spin", "#reg-btn-txt", true, "Creating account…");
  try {
    const r = await fetch(API + "/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, password })
    });
    const data = await readJsonSafe(r);
    if (!r.ok) throw new Error(data.error || "Registration failed.");
    completeAuth(data, true);
  } catch (err) {
    errEl.textContent = err.message;
    window.Hrdaya3D?.triggerShake(flipCard);
  } finally {
    setLoading("#reg-btn", "#reg-spin", "#reg-btn-txt", false, "Create Account");
  }
};

// Forgot Password Floating 3D Modal
const forgotModal = $("#forgot-modal");
$("#open-forgot").onclick = () => {
  $("#fp-email").value = $("#login-email").value.trim();
  $("#fp-err-1").textContent = "";
  $("#fp-err-2").textContent = "";
  $("#forgot-step-1").hidden = false;
  $("#forgot-step-2").hidden = true;
  forgotModal.hidden = false;
};
$("#close-forgot").onclick = () => { forgotModal.hidden = true; };
$("#fp-back-btn").onclick = () => {
  $("#forgot-step-1").hidden = false;
  $("#forgot-step-2").hidden = true;
};

$("#fp-send-btn").onclick = async () => {
  const email = $("#fp-email").value.trim().toLowerCase();
  $("#fp-err-1").textContent = "";
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    $("#fp-err-1").textContent = "Enter a valid email address.";
    return;
  }
  setLoading("#fp-send-btn", "#fp-spin-1", null, true);
  try {
    const r = await fetch(API + "/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email })
    });
    const data = await readJsonSafe(r);
    if (!r.ok) throw new Error(data.error || "Failed to generate reset code.");
    $("#fp-info").textContent = data.dev_reset_code
      ? `${data.message} Local reset code: ${data.dev_reset_code}`
      : data.message;
    if (data.dev_reset_code) $("#fp-code").value = data.dev_reset_code;
    $("#forgot-step-1").hidden = true;
    $("#forgot-step-2").hidden = false;
  } catch (err) {
    $("#fp-err-1").textContent = err.message;
  } finally {
    setLoading("#fp-send-btn", "#fp-spin-1", null, false);
  }
};

$("#fp-reset-btn").onclick = async () => {
  const email = $("#fp-email").value.trim().toLowerCase();
  const code = $("#fp-code").value.trim();
  const new_password = $("#fp-new-pass").value;
  $("#fp-err-2").textContent = "";
  setLoading("#fp-reset-btn", "#fp-spin-2", null, true);
  try {
    const r = await fetch(API + "/auth/reset-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, code, new_password })
    });
    const data = await readJsonSafe(r);
    if (!r.ok) throw new Error(data.error || "Reset failed.");
    forgotModal.hidden = true;
    flipCard.classList.remove("is-flipped");
    $("#login-email").value = email;
    $("#login-err").style.color = "var(--ok)";
    $("#login-err").textContent = data.message;
  } catch (err) {
    $("#fp-err-2").textContent = err.message;
  } finally {
    setLoading("#fp-reset-btn", "#fp-spin-2", null, false);
  }
};

// Google Sign-In & Sign-Up Buttons
async function initGoogleSignIn() {
  const noteL = $("#g-note-login");
  const noteS = $("#g-note-signup");
  try {
    const r = await fetch(API + "/auth/config");
    const cfg = await readJsonSafe(r);
    if (!cfg.google_enabled || !cfg.google_client_id) {
      const msg = "Google Sign-In activates once GOOGLE_CLIENT_ID is set in backend/.env.";
      if (noteL) noteL.textContent = msg;
      if (noteS) noteS.textContent = msg;
      return;
    }
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = () => {
      if (!window.google || !window.google.accounts) return;
      window.google.accounts.id.initialize({
        client_id: cfg.google_client_id,
        callback: async resp => {
          try {
            const res = await fetch(API + "/auth/google", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ credential: resp.credential })
            });
            const data = await readJsonSafe(res);
            if (!res.ok) throw new Error(data.error || "Google authentication failed.");
            completeAuth(data, $("#remember-me")?.checked);
          } catch (err) {
            $("#login-err").textContent = err.message;
            window.Hrdaya3D?.triggerShake(flipCard);
          }
        }
      });
      window.google.accounts.id.renderButton($("#g-btn-login"), { theme: "outline", size: "large", width: 360, text: "continue_with" });
      window.google.accounts.id.renderButton($("#g-btn-signup"), { theme: "outline", size: "large", width: 360, text: "signup_with" });
    };
    document.head.appendChild(script);
  } catch (e) {
    if (noteL) noteL.textContent = "Connect to Flask backend to enable Google Sign-In.";
  }
}

if (getStoredToken()) {
  window.location.href = "dashboard.html";
} else {
  initGoogleSignIn();
}
