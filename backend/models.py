from datetime import datetime
from werkzeug.security import check_password_hash, generate_password_hash

from firestore_store import FirestoreModel


class User(FirestoreModel):
    __collection__ = "users"
    _fields = {
        "name": "",
        "email": "",
        "password_hash": None,
        "google_id": None,
        "firebase_uid": None,
        "auth_provider": "email",
        "avatar_url": "",
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at",)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)


class UserProfile(FirestoreModel):
    __collection__ = "user_profiles"
    _fields = {
        "user_id": None,
        "course": "",
        "bio": "",
        "notifications": "{}",
        "theme": "light",
        "theme_accent": "indigo",
        "daily_study_goal_mins": 120,
        "focus_mins": 25,
        "short_break_mins": 5,
        "long_break_mins": 15,
        "long_break_interval": 4,
        "updated_at": datetime.utcnow,
    }
    _datetime_fields = ("updated_at",)
    _auto_update_fields = ("updated_at",)


class TokenBlocklist(FirestoreModel):
    __collection__ = "token_blocklist"
    _fields = {
        "jti": "",
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at",)


class UserSession(FirestoreModel):
    __collection__ = "user_sessions"
    _fields = {
        "user_id": None,
        "jti": "",
        "user_agent": "",
        "ip_address": "",
        "revoked": False,
        "created_at": datetime.utcnow,
        "last_active_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at", "last_active_at")
    _auto_update_fields = ("last_active_at",)


class PasswordResetCode(FirestoreModel):
    __collection__ = "password_reset_codes"
    _fields = {
        "user_id": None,
        "email": "",
        "code": "",
        "expires_at": None,
        "used": False,
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("expires_at", "created_at")


class Subject(FirestoreModel):
    __collection__ = "subjects"
    _fields = {
        "user_id": None,
        "name": "",
        "code": "",
        "grade": "",
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at",)


class Task(FirestoreModel):
    __collection__ = "tasks"
    _fields = {
        "user_id": None,
        "subject_id": None,
        "title": "",
        "task_type": "study",
        "priority": "Medium",
        "due_date": None,
        "scheduled_date": None,
        "start_time": "",
        "end_time": "",
        "reminder_at": None,
        "notes": "",
        "completed": False,
        "created_at": datetime.utcnow,
    }
    _date_fields = ("due_date", "scheduled_date")
    _datetime_fields = ("reminder_at", "created_at")


class StudyTimetable(FirestoreModel):
    __collection__ = "study_timetables"
    _fields = {
        "user_id": None,
        "title": "",
        "plan_type": "weekly",
        "start_date": None,
        "end_date": None,
        "slots_json": "[]",
        "created_at": datetime.utcnow,
    }
    _date_fields = ("start_date", "end_date")
    _datetime_fields = ("created_at",)


class Note(FirestoreModel):
    __collection__ = "notes"
    _fields = {
        "user_id": None,
        "subject_id": None,
        "title": "",
        "content": "",
        "is_pinned": False,
        "ai_summary": "",
        "ai_explanation": "",
        "key_points": "",
        "revision_points": "",
        "flashcards_json": "[]",
        "created_at": datetime.utcnow,
        "updated_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at", "updated_at")
    _auto_update_fields = ("updated_at",)


class ChatSession(FirestoreModel):
    __collection__ = "chat_sessions"
    _fields = {
        "user_id": None,
        "subject_id": None,
        "title": "New Study Chat",
        "created_at": datetime.utcnow,
        "updated_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at", "updated_at")
    _auto_update_fields = ("updated_at",)


class ChatMessage(FirestoreModel):
    __collection__ = "chat_messages"
    _fields = {
        "session_id": None,
        "role": "user",
        "mode": "general",
        "content": "",
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at",)


class Goal(FirestoreModel):
    __collection__ = "goals"
    _fields = {
        "user_id": None,
        "title": "",
        "target": 100,
        "progress": 0,
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at",)


class Resource(FirestoreModel):
    __collection__ = "resources"
    _fields = {
        "user_id": None,
        "subject_id": None,
        "title": "",
        "category": "General",
        "url": "",
        "kind": "Link",
        "file_name": "",
        "stored_path": "",
        "mime_type": "",
        "file_size": 0,
        "ai_summary": "",
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at",)


class FocusSession(FirestoreModel):
    __collection__ = "focus_sessions"
    _fields = {
        "user_id": None,
        "subject_id": None,
        "task_id": None,
        "session_type": "focus",
        "minutes": 0,
        "completed": True,
        "note": "",
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at",)


class CareerPlan(FirestoreModel):
    __collection__ = "career_plans"
    _fields = {
        "user_id": None,
        "target_role": "",
        "interests": "",
        "skills": "",
        "career_paths_json": "[]",
        "roadmap_json": "[]",
        "skill_gaps_json": "[]",
        "projects_json": "[]",
        "certifications_json": "[]",
        "interview_qa_json": "[]",
        "recommendations": "",
        "resume_feedback": "",
        "updated_at": datetime.utcnow,
    }
    _datetime_fields = ("updated_at",)
    _auto_update_fields = ("updated_at",)


class QuizQuestion(FirestoreModel):
    __collection__ = "quiz_questions"
    _fields = {
        "user_id": None,
        "topic": "General",
        "question": "",
        "options_json": "[]",
        "correct_index": 0,
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at",)


class QuizAttempt(FirestoreModel):
    __collection__ = "quiz_attempts"
    _fields = {
        "user_id": None,
        "topic": "General",
        "total_questions": 0,
        "correct_count": 0,
        "score_percent": 0,
        "created_at": datetime.utcnow,
    }
    _datetime_fields = ("created_at",)
