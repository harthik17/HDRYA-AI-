import os
from unittest.mock import MagicMock, patch

import pytest
import requests

from extensions import db
from models import User


def _register_and_login(client, name="Alice Student", email="alice@example.com", password="Password123"):
    r = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert r.status_code == 201, r.get_json()
    data = r.get_json()
    return data["access_token"], data["user"]


def _auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def test_health_and_tables_created(app, client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.get_json()
    assert body["status"] == "ok"
    assert body["db_backend"] == "firebase_firestore"
    assert body["db_ready"] is True


def test_auth_password_hashing_and_jwt_protection(app, client):
    # Protected endpoints must reject missing or malformed tokens
    for path in ["/api/auth/me", "/api/dashboard", "/api/tasks", "/api/subjects", "/api/notes"]:
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"Authorization": "Bearer bad.token.here"}).status_code == 401

    # Registration validation
    bad = client.post("/api/auth/register", json={"name": "A", "email": "not-email", "password": "short"})
    assert bad.status_code == 400

    token, user = _register_and_login(client)

    # Password must be hashed in DB
    with app.app_context():
        u = db.session.get(User, user["id"])
        assert u is not None
        assert u.password_hash != "Password123"
        assert u.check_password("Password123")
        assert not u.check_password("WrongPass1")

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"name": "Alice 2", "email": "alice@example.com", "password": "Password123"},
    )
    assert dup.status_code == 409

    # Wrong login rejected
    assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Wrong123"}).status_code == 401

    # Logout revokes the token server-side
    assert client.get("/api/auth/me", headers=_auth_header(token)).status_code == 200
    out = client.post("/api/auth/logout", headers=_auth_header(token))
    assert out.status_code == 200
    assert client.get("/api/auth/me", headers=_auth_header(token)).status_code == 401


def test_settings_profile_and_password_change(client):
    token, _ = _register_and_login(client)
    hdr = _auth_header(token)

    r = client.patch(
        "/api/auth/me",
        headers=hdr,
        json={
            "name": "Alice Updated",
            "course": "B.Tech CS",
            "bio": "Studying algorithms",
            "notifications": {"Deadline alerts": True, "Quiz results": False},
        },
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["name"] == "Alice Updated"
    assert body["course"] == "B.Tech CS"
    assert body["notifications"]["Deadline alerts"] is True

    # Wrong current password rejected
    bad_pw = client.post(
        "/api/auth/change-password",
        headers=hdr,
        json={"current_password": "WrongPassword1", "new_password": "NewPassword99"},
    )
    assert bad_pw.status_code == 401

    # Valid password change succeeds
    ok_pw = client.post(
        "/api/auth/change-password",
        headers=hdr,
        json={"current_password": "Password123", "new_password": "NewPassword99"},
    )
    assert ok_pw.status_code == 200

    # Old password fails, new password succeeds
    assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Password123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "NewPassword99"}).status_code == 200


def test_crud_modules_and_dashboard(client):
    token, _ = _register_and_login(client)
    hdr = _auth_header(token)

    # Subjects CRUD
    s = client.post("/api/subjects", headers=hdr, json={"name": "Data Structures", "code": "CS201", "grade": "A"})
    assert s.status_code == 201
    sid = s.get_json()["id"]
    assert len(client.get("/api/subjects", headers=hdr).get_json()) == 1
    assert client.patch(f"/api/subjects/{sid}", headers=hdr, json={"grade": "A+"}).get_json()["grade"] == "A+"

    # Tasks CRUD with date validation
    assert client.post("/api/tasks", headers=hdr, json={"title": "Bad date", "due_date": "27/11/2026"}).status_code == 400
    t = client.post("/api/tasks", headers=hdr, json={"title": "Revise trees", "due_date": "2026-11-27"})
    assert t.status_code == 201
    tid = t.get_json()["id"]
    assert client.patch(f"/api/tasks/{tid}", headers=hdr, json={"completed": True}).get_json()["completed"] is True

    # Notes CRUD
    n = client.post("/api/notes", headers=hdr, json={"title": "Graphs", "content": "BFS and DFS"})
    assert n.status_code == 201
    nid = n.get_json()["id"]
    assert client.patch(f"/api/notes/{nid}", headers=hdr, json={"content": "BFS, DFS, Dijkstra"}).get_json()["content"] == "BFS, DFS, Dijkstra"

    # Goals CRUD
    g = client.post("/api/goals", headers=hdr, json={"title": "Finish 10 chapters", "target": 10, "progress": 4})
    assert g.status_code == 201
    gid = g.get_json()["id"]
    assert client.patch(f"/api/goals/{gid}", headers=hdr, json={"progress": 7}).get_json()["progress"] == 7

    # Resources CRUD
    res = client.post("/api/resources", headers=hdr, json={"title": "OS Notes", "category": "Systems", "kind": "PDF", "url": "https://example.com/os.pdf"})
    assert res.status_code == 201
    rid = res.get_json()["id"]
    assert client.patch(f"/api/resources/{rid}", headers=hdr, json={"kind": "Link"}).get_json()["kind"] == "Link"

    # Focus sessions
    assert client.post("/api/focus/sessions", headers=hdr, json={"minutes": 0}).status_code == 400
    assert client.post("/api/focus/sessions", headers=hdr, json={"minutes": 25}).status_code == 201
    fs = client.get("/api/focus/sessions", headers=hdr).get_json()
    assert fs["total_minutes"] == 25
    assert len(fs["weekly_focus"]) == 7

    # Quiz creation, import, submission & history
    q1 = client.post(
        "/api/quizzes/questions",
        headers=hdr,
        json={"topic": "DSA", "question": "Binary search complexity?", "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"], "correct_index": 1},
    )
    assert q1.status_code == 201
    q1_id = q1.get_json()["id"]

    imp = client.post(
        "/api/quizzes/import",
        headers=hdr,
        json={"questions": [{"topic": "DSA", "question": "FIFO structure?", "options": ["Stack", "Queue", "Tree", "Graph"], "correct_index": 1}]},
    )
    assert imp.status_code == 201
    q2_id = imp.get_json()["questions"][0]["id"]

    sub = client.post(
        "/api/quizzes/submit",
        headers=hdr,
        json={"topic": "DSA", "answers": [{"question_id": q1_id, "selected_index": 1}, {"question_id": q2_id, "selected_index": 0}]},
    )
    assert sub.status_code == 201
    assert sub.get_json()["attempt"]["score_percent"] == 50
    assert len(client.get("/api/quizzes/attempts", headers=hdr).get_json()) == 1

    # Dashboard aggregates
    dash = client.get("/api/dashboard", headers=hdr).get_json()
    assert dash["subjects"] == 1
    assert dash["tasks_total"] == 1
    assert dash["tasks_done"] == 1
    assert dash["notes"] == 1
    assert dash["goals"] == 1
    assert dash["focus_minutes"] == 25
    assert dash["quiz_attempts"] == 1
    assert dash["avg_quiz_score"] == 50

    # Deletions
    assert client.delete(f"/api/subjects/{sid}", headers=hdr).status_code == 200
    assert client.delete(f"/api/tasks/{tid}", headers=hdr).status_code == 200
    assert client.delete(f"/api/notes/{nid}", headers=hdr).status_code == 200
    assert client.delete(f"/api/goals/{gid}", headers=hdr).status_code == 200
    assert client.delete(f"/api/resources/{rid}", headers=hdr).status_code == 200
    assert client.delete(f"/api/quizzes/questions/{q1_id}", headers=hdr).status_code == 200


def test_user_data_isolation(client):
    tok_a, _ = _register_and_login(client, "Alice", "alice_iso@example.com")
    tok_b, _ = _register_and_login(client, "Bob", "bob_iso@example.com")
    hdr_a, hdr_b = _auth_header(tok_a), _auth_header(tok_b)

    subj_id = client.post("/api/subjects", headers=hdr_a, json={"name": "Alice Secret Subject"}).get_json()["id"]
    task_id = client.post("/api/tasks", headers=hdr_a, json={"title": "Alice Task"}).get_json()["id"]
    note_id = client.post("/api/notes", headers=hdr_a, json={"title": "Alice Note"}).get_json()["id"]
    goal_id = client.post("/api/goals", headers=hdr_a, json={"title": "Alice Goal"}).get_json()["id"]
    res_id = client.post("/api/resources", headers=hdr_a, json={"title": "Alice Res"}).get_json()["id"]
    q_id = client.post(
        "/api/quizzes/questions",
        headers=hdr_a,
        json={"question": "Alice Q?", "options": ["A", "B", "C", "D"], "correct_index": 0},
    ).get_json()["id"]

    # Bob sees empty lists
    assert client.get("/api/subjects", headers=hdr_b).get_json() == []
    assert client.get("/api/tasks", headers=hdr_b).get_json() == []
    assert client.get("/api/notes", headers=hdr_b).get_json() == []
    assert client.get("/api/goals", headers=hdr_b).get_json() == []
    assert client.get("/api/resources", headers=hdr_b).get_json() == []
    assert client.get("/api/quizzes/questions", headers=hdr_b).get_json() == []

    # Bob cannot modify or delete Alice's records
    for path, item_id in [
        ("/api/subjects", subj_id),
        ("/api/tasks", task_id),
        ("/api/notes", note_id),
        ("/api/goals", goal_id),
        ("/api/resources", res_id),
    ]:
        assert client.patch(f"{path}/{item_id}", headers=hdr_b, json={"title": "Hacked", "name": "Hacked"}).status_code == 404
        assert client.delete(f"{path}/{item_id}", headers=hdr_b).status_code == 404

    assert client.delete(f"/api/quizzes/questions/{q_id}", headers=hdr_b).status_code == 404
    assert client.post("/api/quizzes/submit", headers=hdr_b, json={"answers": [{"question_id": q_id, "selected_index": 0}]}).status_code == 404


def test_ai_missing_and_invalid_key_handling(app, client):
    token, _ = _register_and_login(client, "AI User", "ai@example.com")
    hdr = _auth_header(token)

    # Missing key returns clear 503
    for path, payload in [
        ("/api/assistant/ask", {"question": "What is HTTP?"}),
        ("/api/notes/generate", {"topic": "TCP/IP"}),
        ("/api/quiz/generate", {"topic": "TCP/IP"}),
        ("/api/career/recommend", {"goal": "Backend Engineer"}),
        ("/api/career/resume-review", {"resume_text": "Built Flask APIs."}),
    ]:
        r = client.post(path, headers=hdr, json=payload)
        assert r.status_code == 503
        assert "AI is not configured" in r.get_json()["error"]

    # Invalid key (provider returns 401) returns clear 503
    app.config["AI_API_KEY"] = "sk-invalid-key"
    bad_resp = MagicMock()
    bad_resp.text = '{"error":"Invalid API key"}'
    err = requests.HTTPError("401 Unauthorized", response=bad_resp)

    with patch("ai_service.requests.post", side_effect=err):
        r = client.post("/api/assistant/ask", headers=hdr, json={"question": "Hello"})
        assert r.status_code == 503
        assert "AI provider request failed" in r.get_json()["error"]


def test_ai_endpoints_with_mocked_openai_provider(app, client):
    token, _ = _register_and_login(client, "AI Mock User", "aimock@example.com")
    hdr = _auth_header(token)
    app.config["AI_API_KEY"] = "sk-test-mock-key"

    def make_resp(content):
        m = MagicMock()
        m.raise_for_status.return_value = None
        m.json.return_value = {"choices": [{"message": {"content": content}}]}
        return m

    with patch("ai_service.requests.post", return_value=make_resp("Step 1: Divide and conquer.")):
        r = client.post("/api/assistant/ask", headers=hdr, json={"question": "Explain merge sort"})
        assert r.status_code == 200
        assert "Divide and conquer" in r.get_json()["answer"]

    with patch("ai_service.requests.post", return_value=make_resp("## Binary Search\n- O(log n) time")):
        r = client.post("/api/notes/generate", headers=hdr, json={"topic": "Binary Search"})
        assert r.status_code == 200
        assert r.get_json()["title"] == "Binary Search"

    quiz_json = '[{"question":"Time of binary search?","options":["O(1)","O(log n)","O(n)","O(n^2)"],"correct_index":1}]'
    with patch("ai_service.requests.post", return_value=make_resp(quiz_json)):
        r = client.post("/api/quiz/generate", headers=hdr, json={"topic": "Algorithms", "save": True})
        assert r.status_code == 200
        assert len(r.get_json()["questions"]) == 1
        assert len(client.get("/api/quizzes/questions", headers=hdr).get_json()) == 1

    career_json = '{"roadmap":[{"title":"APIs","detail":"Build REST services"}],"skill_gaps":[{"skill":"SQL","readiness":65}],"recommendations":"Build two backend projects."}'
    with patch("ai_service.requests.post", return_value=make_resp(career_json)):
        r = client.post("/api/career/recommend", headers=hdr, json={"goal": "Backend Engineer"})
        assert r.status_code == 200
        assert r.get_json()["roadmap"][0]["title"] == "APIs"

    with patch("ai_service.requests.post", return_value=make_resp("Add metrics to your Flask project.")):
        r = client.post("/api/career/resume-review", headers=hdr, json={"resume_text": "Flask developer"})
        assert r.status_code == 200
        assert "Flask" in r.get_json()["feedback"]


def test_firebase_auth_token_exchange(client):
    claims = {
        "uid": "firebase-uid-123",
        "email": "fbstudent@example.com",
        "name": "Firebase Student",
        "picture": "https://example.com/fb.png",
        "firebase": {"sign_in_provider": "google.com"},
    }
    with patch("routes.auth.verify_firebase_id_token", return_value=claims):
        r = client.post("/api/auth/firebase", json={"id_token": "fake-firebase-id-token"})
        assert r.status_code == 200, r.get_json()
        body = r.get_json()
        assert body["access_token"]
        assert body["user"]["email"] == "fbstudent@example.com"
        assert body["user"]["auth_provider"] == "google"
        tok = body["access_token"]

    me = client.get("/api/auth/me", headers=_auth_header(tok))
    assert me.status_code == 200
    assert me.get_json()["name"] == "Firebase Student"
    assert client.get("/api/dashboard", headers=_auth_header(tok)).status_code == 200


@pytest.mark.skipif(
    not (os.getenv("LIVE_AI_TEST") == "1" and (os.getenv("GEMINI_API_KEY") or os.getenv("AI_API_KEY"))),
    reason="External GEMINI_API_KEY/AI_API_KEY not configured for live API test (set LIVE_AI_TEST=1)",
)
def test_live_ai_api(app, client):
    token, _ = _register_and_login(client, "Live AI", "liveai@example.com")
    app.config["GEMINI_API_KEY"] = os.getenv("GEMINI_API_KEY", "")
    app.config["AI_API_KEY"] = os.getenv("AI_API_KEY", "")
    r = client.post("/api/assistant/ask", headers=_auth_header(token), json={"question": "Say hello in 3 words."})
    assert r.status_code == 200
    assert r.get_json()["answer"].strip()


def _assert_pdf(resp):
    assert resp.status_code == 200
    assert resp.mimetype == "application/pdf"
    assert resp.data.startswith(b"%PDF-")
    assert len(resp.data) > 500


def test_google_auth_sessions_preferences_and_account_deletion(app, client):
    assert client.get("/api/auth/config").get_json()["google_enabled"] is False
    app.config["GOOGLE_CLIENT_ID"] = "test-google-client-id"
    assert client.get("/api/auth/config").get_json()["google_enabled"] is True

    fake_claims = {
        "sub": "google-sub-123",
        "email": "gstudent@example.com",
        "email_verified": True,
        "name": "Google Student",
        "picture": "https://example.com/pic.png",
    }
    with patch("routes.auth.google_id_token.verify_oauth2_token", return_value=fake_claims):
        r = client.post("/api/auth/google", json={"credential": "fake-id-token"})
        assert r.status_code == 200, r.get_json()
        tok1 = r.get_json()["access_token"]
        assert r.get_json()["user"]["auth_provider"] == "google"

    # Second session + preferences update
    with patch("routes.auth.google_id_token.verify_oauth2_token", return_value=fake_claims):
        tok2 = client.post("/api/auth/google", json={"credential": "fake-id-token"}).get_json()["access_token"]

    hdr1 = _auth_header(tok1)
    hdr2 = _auth_header(tok2)

    upd = client.patch(
        "/api/auth/me",
        headers=hdr1,
        json={"theme": "light", "theme_accent": "teal", "daily_study_goal_mins": 180, "focus_mins": 30},
    )
    assert upd.status_code == 200
    assert upd.get_json()["theme"] == "light"
    assert upd.get_json()["daily_study_goal_mins"] == 180

    sessions = client.get("/api/auth/sessions", headers=hdr1).get_json()
    assert len(sessions) == 2
    other_id = [s["id"] for s in sessions if not s["is_current"]][0]
    assert client.delete(f"/api/auth/sessions/{other_id}", headers=hdr1).status_code == 200
    assert client.get("/api/auth/me", headers=hdr2).status_code == 401

    # Delete Google-only account requires DELETE confirmation
    assert client.delete("/api/auth/account", headers=hdr1, json={"confirm": "NOPE"}).status_code == 400
    assert client.delete("/api/auth/account", headers=hdr1, json={"confirm": "DELETE"}).status_code == 200
    assert client.get("/api/auth/me", headers=hdr1).status_code == 401


def test_all_nine_modules_and_real_pdf_downloads(app, client):
    import io

    token, _ = _register_and_login(client, "PDF Student", "pdf@example.com")
    hdr = _auth_header(token)
    app.config["AI_API_KEY"] = "sk-test-key"

    def make_resp(content):
        m = MagicMock()
        m.raise_for_status.return_value = None
        m.json.return_value = {"choices": [{"message": {"content": content}}]}
        return m

    # Subject
    subj_id = client.post("/api/subjects", headers=hdr, json={"name": "Computer Networks", "code": "CS302"}).get_json()["id"]

    # Module 3: AI Study Assistant multi-turn + PDF
    with patch("ai_service.requests.post", return_value=make_resp("The OSI model has 7 layers.")):
        a1 = client.post("/api/assistant/ask", headers=hdr, json={"question": "Explain the OSI model", "mode": "concept", "subject_id": subj_id})
        assert a1.status_code == 200
        sid = a1.get_json()["session_id"]

    with patch("ai_service.requests.post", return_value=make_resp("Layer 3 is the Network layer (IP).")):
        a2 = client.post("/api/assistant/ask", headers=hdr, json={"session_id": sid, "question": "Give an example of Layer 3"})
        assert a2.status_code == 200

    hist = client.get(f"/api/assistant/sessions/{sid}", headers=hdr).get_json()
    assert len(hist["messages"]) == 4
    _assert_pdf(client.get(f"/api/assistant/sessions/{sid}/pdf", headers=hdr))

    # Module 4: Smart Study Planner tasks + AI timetable + Daily & Weekly PDFs
    t = client.post(
        "/api/tasks",
        headers=hdr,
        json={
            "title": "CN Midterm Exam",
            "subject_id": subj_id,
            "task_type": "exam",
            "priority": "High",
            "due_date": "2026-12-05",
            "scheduled_date": "2026-11-29",
            "start_time": "09:00",
            "end_time": "11:00",
        },
    )
    assert t.status_code == 201
    assert t.get_json()["priority"] == "High"

    tt_json = '{"title":"Two-Week Exam Plan","slots":[{"day":"Mon","date":"2026-11-30","time":"09:00-11:00","subject":"Computer Networks","topic":"OSI & TCP/IP","priority":"High"}]}'
    with patch("ai_service.requests.post", return_value=make_resp(tt_json)):
        tt = client.post("/api/planner/ai-timetable", headers=hdr, json={"plan_type": "weekly", "hours_per_day": 4})
        assert tt.status_code == 201
        assert len(tt.get_json()["slots"]) == 1

    _assert_pdf(client.get("/api/planner/pdf?view=daily&date=2026-11-29", headers=hdr))
    _assert_pdf(client.get("/api/planner/pdf?view=weekly&date=2026-11-29", headers=hdr))

    # Module 5: Smart Notes pin/filter/AI tools + PDF
    nid = client.post(
        "/api/notes",
        headers=hdr,
        json={"title": "OSI Layers", "content": "Physical, Data Link, Network, Transport, Session, Presentation, Application.", "subject_id": subj_id, "is_pinned": True},
    ).get_json()["id"]

    note_ai_json = '{"ai_summary":"7 layers of networking.","ai_explanation":"Each layer has one clear job.","key_points":"- Layer 3: Routing","revision_points":"- Remember PDUs","flashcards":[{"question":"Which layer routes packets?","answer":"Network layer"}]}'
    with patch("ai_service.requests.post", return_value=make_resp(note_ai_json)):
        proc = client.post(f"/api/notes/{nid}/ai-process", headers=hdr, json={"action": "all"})
        assert proc.status_code == 200
        assert proc.get_json()["flashcards"][0]["answer"] == "Network layer"

    assert len(client.get("/api/notes?pinned=true&q=OSI", headers=hdr).get_json()) == 1
    _assert_pdf(client.get(f"/api/notes/{nid}/pdf?section=all", headers=hdr))
    _assert_pdf(client.get(f"/api/notes/{nid}/pdf?section=revision", headers=hdr))

    # Module 6: Focus Timer + PDF report
    assert client.post("/api/focus/sessions", headers=hdr, json={"minutes": 25, "session_type": "focus", "subject_id": subj_id}).status_code == 201
    _assert_pdf(client.get("/api/focus/report/pdf?range=week", headers=hdr))

    # Module 7: My Resources file upload + download/preview + AI summary + Summary PDF
    up = client.post(
        "/api/resources",
        headers=hdr,
        data={"title": "SQL Cheat Sheet", "subject_id": str(subj_id), "file": (io.BytesIO(b"SELECT * FROM students WHERE active = 1;"), "sql_notes.txt")},
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    rid = up.get_json()["id"]
    assert up.get_json()["has_file"] is True

    dl = client.get(f"/api/resources/{rid}/file?download=1", headers=hdr)
    assert dl.status_code == 200
    assert b"SELECT * FROM students" in dl.data

    with patch("ai_service.requests.post", return_value=make_resp("Covers SELECT queries and WHERE filtering.")):
        rsum = client.post(f"/api/resources/{rid}/summarize", headers=hdr)
        assert rsum.status_code == 200
        assert "SELECT" in rsum.get_json()["ai_summary"]
    _assert_pdf(client.get(f"/api/resources/{rid}/summary/pdf", headers=hdr))

    # Module 8: Career Guidance + Interview Prep + PDF
    career_json = '{"career_paths":[{"role":"Security Analyst","fit":"92%","reason":"Strong networking base"}],"roadmap":[{"title":"Linux & Networking","detail":"Master TCP/IP"}],"skill_gaps":[{"skill":"Python Scripting","readiness":60,"action":"Build port scanner"}],"projects":[{"title":"Packet Sniffer","description":"Analyze traffic"}],"certifications":[{"name":"CompTIA Security+","provider":"CompTIA"}],"recommendations":"Practice labs weekly."}'
    with patch("ai_service.requests.post", return_value=make_resp(career_json)):
        cr = client.post("/api/career/recommend", headers=hdr, json={"goal": "Cybersecurity Analyst", "interests": "Networking", "skills": "Linux"})
        assert cr.status_code == 200
        assert cr.get_json()["career_paths"][0]["role"] == "Security Analyst"

    with patch("ai_service.requests.post", return_value=make_resp('[{"category":"Technical","question":"What is a 3-way handshake?","tip":"SYN, SYN-ACK, ACK"}]')):
        ip = client.post("/api/career/interview-prep", headers=hdr, json={"target_role": "Cybersecurity Analyst"})
        assert ip.status_code == 200
        assert len(ip.get_json()["interview_qa"]) == 1

    _assert_pdf(client.get("/api/career/pdf", headers=hdr))

    # Module 2: Dashboard summary includes all new metrics
    dash = client.get("/api/dashboard", headers=hdr).get_json()
    assert dash["subjects"] == 1
    assert dash["notes"] == 1
    assert dash["tasks_pending"] == 1
    assert dash["today_focus_minutes"] == 25
    assert len(dash["recent_activity"]) >= 2

    # Timetable manual/offline save + apply to calendar + delete
    saved_tt = client.post(
        "/api/planner/timetables",
        headers=hdr,
        json={
            "title": "Smart Weekly Plan",
            "plan_type": "weekly",
            "start_date": "2026-11-29",
            "slots": [{"day": "Sun", "date": "2026-11-29", "time": "08:00-09:30", "subject": "Computer Networks", "topic": "Routing", "priority": "High"}],
        },
    )
    assert saved_tt.status_code == 201
    tt_id = saved_tt.get_json()["id"]
    applied = client.post(f"/api/planner/timetables/{tt_id}/apply", headers=hdr)
    assert applied.status_code == 201
    assert applied.get_json()["created"][0]["start_time"] == "08:00"
    assert client.delete(f"/api/planner/timetables/{tt_id}", headers=hdr).status_code == 200


def test_forgot_and_reset_password_flow(client):
    _register_and_login(client, "Reset User", "reset@example.com", "OldPass123")
    fp = client.post("/api/auth/forgot-password", json={"email": "reset@example.com"})
    assert fp.status_code == 200
    code = fp.get_json()["dev_reset_code"]
    assert len(code) == 6

    bad = client.post("/api/auth/reset-password", json={"email": "reset@example.com", "code": "000000", "new_password": "NewPass123"})
    assert bad.status_code == 400

    ok = client.post("/api/auth/reset-password", json={"email": "reset@example.com", "code": code, "new_password": "NewPass123"})
    assert ok.status_code == 200

    assert client.post("/api/auth/login", json={"email": "reset@example.com", "password": "OldPass123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "reset@example.com", "password": "NewPass123"}).status_code == 200


def test_gemini_provider_and_ai_insights(app, client):
    token, _ = _register_and_login(client, "Gemini User", "gemini@example.com")
    hdr = _auth_header(token)
    app.config["GEMINI_API_KEY"] = "AQ.test-gemini-key"
    app.config["GEMINI_MODEL"] = "gemini-3.5-flash"

    fake_resp = MagicMock()
    fake_resp.text = "1. Review TCP/IP.\n2. Run one 25m focus sprint."
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = fake_resp

    with patch("gemini_service.genai.Client", return_value=fake_client) as mock_ctor:
        ask = client.post("/api/assistant/ask", headers=hdr, json={"question": "What is TLS?"})
        assert ask.status_code == 200
        assert "TCP/IP" in ask.get_json()["answer"]

        dash_rec = client.post("/api/dashboard/recommendations", headers=hdr)
        assert dash_rec.status_code == 200
        assert "recommendations" in dash_rec.get_json()

        foc_sug = client.post("/api/focus/suggestions", headers=hdr)
        assert foc_sug.status_code == 200
        assert "suggestions" in foc_sug.get_json()

        mock_ctor.assert_called_with(api_key="AQ.test-gemini-key")
