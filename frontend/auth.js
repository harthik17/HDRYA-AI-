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

function mapFirebaseAuthError(err) {
  const code = (err && err.code) || "";
  if (code === "auth/invalid-credential" || code === "auth/wrong-password" || code === "auth/user-not-found") {
    return "Email or password is incorrect.";
  }
  if (code === "auth/email-already-in-use") {
    return "An account with this email already exists.";
  }
  if (code === "auth/weak-password") {
    return "Password must be 8+ characters with a letter and number.";
  }
  if (code === "auth/invalid-email") {
    return "Enter a valid email address.";
  }
  if (code === "auth/popup-closed-by-user") {
    return "Google sign-in popup was closed before completing.";
  }
  if (code === "auth/operation-not-allowed") {
    return "Enable Email/Password & Google providers in Firebase Authentication → Sign-in method.";
  }
  if (code === "auth/unauthorized-domain") {
    return "Add this domain under Firebase Authentication → Settings → Authorized domains.";
  }
  return (err && err.message) || "Authentication failed.";
}

async function exchangeFirebaseSession(fbUser, extra = {}) {
  await window.syncFirebaseUserDoc?.(fbUser, extra);
  const idToken = await fbUser.getIdToken();
  const res = await fetch(API + "/auth/firebase", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id_token: idToken, name: extra.name || fbUser.displayName || "" })
  });
  const data = await readJsonSafe(res);
  if (!res.ok) throw new Error(data.error || "Failed to establish session.");
  return data;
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
  errEl.style.color = "";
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
    const fb = window.initHrdayaFirebase?.();
    let data;
    if (fb && fb.auth) {
      try {
        const cred = await fb.auth.signInWithEmailAndPassword(email, password);
        data = await exchangeFirebaseSession(cred.user, { auth_provider: "email" });
      } catch (fbErr) {
        if (fbErr && fbErr.code && fbErr.code.startsWith("auth/")) {
          throw new Error(mapFirebaseAuthError(fbErr));
        }
        throw fbErr;
      }
    } else {
      const r = await fetch(API + "/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password })
      });
      data = await readJsonSafe(r);
      if (!r.ok) throw new Error(data.error || "Login failed.");
    }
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
    const fb = window.initHrdayaFirebase?.();
    let data;
    if (fb && fb.auth) {
      try {
        const cred = await fb.auth.createUserWithEmailAndPassword(email, password);
        await cred.user.updateProfile({ displayName: name });
        data = await exchangeFirebaseSession(cred.user, { name, auth_provider: "email" });
      } catch (fbErr) {
        if (fbErr && fbErr.code && fbErr.code.startsWith("auth/")) {
          throw new Error(mapFirebaseAuthError(fbErr));
        }
        throw fbErr;
      }
    } else {
      const r = await fetch(API + "/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, email, password })
      });
      data = await readJsonSafe(r);
      if (!r.ok) throw new Error(data.error || "Registration failed.");
    }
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
  $("#fp-err-1").style.color = "";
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
  const errEl = $("#fp-err-1");
  errEl.style.color = "";
  errEl.textContent = "";
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    errEl.textContent = "Enter a valid email address.";
    return;
  }
  setLoading("#fp-send-btn", "#fp-spin-1", null, true);
  try {
    const fb = window.initHrdayaFirebase?.();
    if (fb && fb.auth) {
      await fb.auth.sendPasswordResetEmail(email);
      errEl.style.color = "var(--ok)";
      errEl.textContent = "Password reset link sent to your email via Firebase.";
      return;
    }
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
    errEl.textContent = err.code ? mapFirebaseAuthError(err) : err.message;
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

// Google Sign-In & Sign-Up Buttons (Firebase Auth Popup primary)
function renderFirebaseGoogleButton(containerSel, label, errSel) {
  const box = $(containerSel);
  if (!box) return;
  box.innerHTML = "";
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "btn-3d ghost-3d";
  btn.style.cssText = "width:100%;display:flex;align-items:center;justify-content:center;gap:10px;padding:10px 14px;";
  btn.innerHTML =
    '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">' +
    '<path fill="#EA4335" d="M12 10.2v3.9h5.4c-.2 1.2-1.5 3.6-5.4 3.6-3.3 0-6-2.7-6-6s2.7-6 6-6c1.9 0 3.1.8 3.8 1.5l2.6-2.5C16.8 3.2 14.6 2.2 12 2.2 6.6 2.2 2.2 6.6 2.2 12s4.4 9.8 9.8 9.8c5.6 0 9.4-4 9.4-9.6 0-.6-.1-1.1-.2-1.6H12z"/>' +
    '<path fill="#4285F4" d="M21.4 12.2c0-.7-.1-1.3-.2-2H12v3.9h5.4c-.3 1.4-1.1 2.5-2.3 3.3l3.6 2.8c2.1-1.9 2.7-4.8 2.7-8z"/>' +
    '<path fill="#FBBC05" d="M6 14.3c-.2-.7-.4-1.5-.4-2.3s.1-1.6.4-2.3L2.3 6.9C1.5 8.4 1 10.1 1 12s.5 3.6 1.3 5.1L6 14.3z"/>' +
    '<path fill="#34A853" d="M12 22c2.7 0 5-.9 6.7-2.4l-3.6-2.8c-.9.6-2.1 1-3.1 1-2.4 0-4.4-1.6-5.1-3.8l-3.7 2.8C4.9 20 8.2 22 12 22z"/>' +
    "</svg>" +
    `<span>${label}</span>`;
  btn.onclick = async () => {
    const errEl = $(errSel);
    if (errEl) {
      errEl.style.color = "";
      errEl.textContent = "";
    }
    btn.disabled = true;
    try {
      const fb = window.initHrdayaFirebase?.();
      if (!fb || !fb.auth || !window.firebase?.auth?.GoogleAuthProvider) {
        throw new Error("Firebase SDK is not loaded.");
      }
      const provider = new window.firebase.auth.GoogleAuthProvider();
      provider.setCustomParameters({ prompt: "select_account" });
      const cred = await fb.auth.signInWithPopup(provider);
      const data = await exchangeFirebaseSession(cred.user, { auth_provider: "google" });
      completeAuth(data, $("#remember-me")?.checked ?? true);
    } catch (err) {
      if (errEl) errEl.textContent = err.code ? mapFirebaseAuthError(err) : err.message;
      window.Hrdaya3D?.triggerShake(flipCard);
    } finally {
      btn.disabled = false;
    }
  };
  box.appendChild(btn);
}

async function initGoogleSignIn() {
  const noteL = $("#g-note-login");
  const noteS = $("#g-note-signup");
  const fb = window.initHrdayaFirebase?.();
  if (fb && fb.auth) {
    renderFirebaseGoogleButton("#g-btn-login", "Continue with Google", "#login-err");
    renderFirebaseGoogleButton("#g-btn-signup", "Sign up with Google", "#reg-err");
    if (noteL) noteL.textContent = "Secured by Firebase Authentication";
    if (noteS) noteS.textContent = "Secured by Firebase Authentication";
    return;
  }

  try {
    const r = await fetch(API + "/auth/config");
    const cfg = await readJsonSafe(r);
    if (!cfg.google_enabled || !cfg.google_client_id) {
      const msg = "Configure Firebase Auth or GOOGLE_CLIENT_ID to enable Google Sign-In.";
      if (noteL) noteL.textContent = msg;
      if (noteS) noteS.textContent = msg;
    }
  } catch (e) {
    if (noteL) noteL.textContent = "Connect to Flask backend to enable Google Sign-In.";
  }
}

if (getStoredToken()) {
  window.location.href = "dashboard.html";
} else {
  initGoogleSignIn();
}
