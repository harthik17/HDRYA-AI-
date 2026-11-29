// Public Firebase Web SDK configuration for HṚDAYA AI (project: hdrya-b4895)
window.HRDAYA_FIREBASE_CONFIG = {
  apiKey: "AIzaSyCK11xjkDBCV2a3sHvCPC25NamdMpOn2hA",
  authDomain: "hdrya-b4895.firebaseapp.com",
  projectId: "hdrya-b4895",
  storageBucket: "hdrya-b4895.firebasestorage.app",
  messagingSenderId: "458387451412",
  appId: "1:458387451412:web:fff04b3652f5aecf350101"
};

window.initHrdayaFirebase = function initHrdayaFirebase() {
  if (!window.firebase || !window.HRDAYA_FIREBASE_CONFIG) return null;
  if (!window.firebase.apps.length) {
    window.firebase.initializeApp(window.HRDAYA_FIREBASE_CONFIG);
  }
  return {
    auth: window.firebase.auth(),
    firestore: window.firebase.firestore ? window.firebase.firestore() : null
  };
};

window.syncFirebaseUserDoc = async function syncFirebaseUserDoc(fbUser, extra = {}) {
  try {
    const fb = window.initHrdayaFirebase();
    if (!fb || !fb.firestore || !fbUser || !fbUser.uid) return;
    await fb.firestore.collection("users").doc(fbUser.uid).set(
      {
        uid: fbUser.uid,
        name: extra.name || fbUser.displayName || (fbUser.email || "").split("@")[0] || "Student",
        email: (fbUser.email || "").toLowerCase(),
        auth_provider: extra.auth_provider || "email",
        updated_at: new Date().toISOString()
      },
      { merge: true }
    );
  } catch (_err) {
    // Non-blocking: backend Firestore sync via firebase-admin handles persistence too.
  }
};

window.firebaseSignOutSafe = async function firebaseSignOutSafe() {
  try {
    const fb = window.initHrdayaFirebase();
    if (fb && fb.auth && fb.auth.currentUser) {
      await fb.auth.signOut();
    }
  } catch (_err) {
    // Ignore client sign-out errors.
  }
};
