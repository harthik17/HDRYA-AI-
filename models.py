from datetime import datetime
from sqlalchemy.dialects.mysql import LONGTEXT
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db

LongText = db.Text().with_variant(LONGTEXT, "mysql")


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=True)
    google_id = db.Column(db.String(128), unique=True, nullable=True, index=True)
    auth_provider = db.Column(db.String(20), nullable=False, default="email")
    avatar_url = db.Column(db.String(500), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)


class UserProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    course = db.Column(db.String(160), default="")
    bio = db.Column(db.Text, default="")
    notifications = db.Column(db.Text, default="{}")
    theme = db.Column(db.String(20), default="light")
    theme_accent = db.Column(db.String(30), default="indigo")
    daily_study_goal_mins = db.Column(db.Integer, default=120)
    focus_mins = db.Column(db.Integer, default=25)
    short_break_mins = db.Column(db.Integer, default=5)
    long_break_mins = db.Column(db.Integer, default=15)
    long_break_interval = db.Column(db.Integer, default=4)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TokenBlocklist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(64), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class UserSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    jti = db.Column(db.String(64), nullable=False, unique=True, index=True)
    user_agent = db.Column(db.String(255), default="")
    ip_address = db.Column(db.String(64), default="")
    revoked = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_active_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PasswordResetCode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    email = db.Column(db.String(255), nullable=False, index=True)
    code = db.Column(db.String(12), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(160), nullable=False)
    code = db.Column(db.String(40), default="")
    grade = db.Column(db.String(20), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=True)
    title = db.Column(db.String(240), nullable=False)
    task_type = db.Column(db.String(20), default="study")  # study | assignment | exam
    priority = db.Column(db.String(10), default="Medium")  # High | Medium | Low
    due_date = db.Column(db.Date, nullable=True)
    scheduled_date = db.Column(db.Date, nullable=True)
    start_time = db.Column(db.String(10), default="")
    end_time = db.Column(db.String(10), default="")
    reminder_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, default="")
    completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class StudyTimetable(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    plan_type = db.Column(db.String(20), default="weekly")  # daily | weekly
    start_date = db.Column(db.Date, nullable=True)
    end_date = db.Column(db.Date, nullable=True)
    slots_json = db.Column(LongText, default="[]")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=True)
    title = db.Column(db.String(240), nullable=False)
    content = db.Column(LongText, default="")
    is_pinned = db.Column(db.Boolean, default=False)
    ai_summary = db.Column(LongText, default="")
    ai_explanation = db.Column(LongText, default="")
    key_points = db.Column(LongText, default="")
    revision_points = db.Column(LongText, default="")
    flashcards_json = db.Column(LongText, default="[]")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ChatSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=True)
    title = db.Column(db.String(200), nullable=False, default="New Study Chat")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.Integer, db.ForeignKey("chat_session.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role = db.Column(db.String(20), nullable=False)  # user | assistant
    mode = db.Column(db.String(30), default="general")
    content = db.Column(LongText, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Goal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(240), nullable=False)
    target = db.Column(db.Integer, default=100)
    progress = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Resource(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=True)
    title = db.Column(db.String(240), nullable=False)
    category = db.Column(db.String(100), default="General")
    url = db.Column(db.String(1000), default="")
    kind = db.Column(db.String(40), default="Link")
    file_name = db.Column(db.String(255), default="")
    stored_path = db.Column(db.String(500), default="")
    mime_type = db.Column(db.String(120), default="")
    file_size = db.Column(db.Integer, default=0)
    ai_summary = db.Column(LongText, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class FocusSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=True)
    task_id = db.Column(db.Integer, db.ForeignKey("task.id"), nullable=True)
    session_type = db.Column(db.String(20), default="focus")  # focus | short_break | long_break
    minutes = db.Column(db.Integer, nullable=False)
    completed = db.Column(db.Boolean, default=True)
    note = db.Column(db.String(240), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CareerPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    target_role = db.Column(db.String(200), default="")
    interests = db.Column(db.Text, default="")
    skills = db.Column(db.Text, default="")
    career_paths_json = db.Column(LongText, default="[]")
    roadmap_json = db.Column(LongText, default="[]")
    skill_gaps_json = db.Column(LongText, default="[]")
    projects_json = db.Column(LongText, default="[]")
    certifications_json = db.Column(LongText, default="[]")
    interview_qa_json = db.Column(LongText, default="[]")
    recommendations = db.Column(LongText, default="")
    resume_feedback = db.Column(LongText, default="")
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class QuizQuestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    topic = db.Column(db.String(160), default="General")
    question = db.Column(db.Text, nullable=False)
    options_json = db.Column(db.Text, nullable=False)
    correct_index = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class QuizAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    topic = db.Column(db.String(160), default="General")
    total_questions = db.Column(db.Integer, nullable=False)
    correct_count = db.Column(db.Integer, nullable=False)
    score_percent = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
