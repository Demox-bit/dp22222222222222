from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from extensions import db

class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Language(db.Model):
    __tablename__ = "languages"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(20), nullable=False, unique=True)

class User(UserMixin, TimestampMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(120))
    gender = db.Column(db.String(30))
    native_language_id = db.Column(db.Integer, db.ForeignKey("languages.id"))
    site_language = db.Column(db.String(10), default="ru")
    ai_response_language = db.Column(db.String(80), default="ru")
    is_verified = db.Column(db.Boolean, default=False)
    is_owner = db.Column(db.Boolean, default=False)
    theme_preference = db.relationship(
        "ThemePreference", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )

    native_language = db.relationship("Language")
    roles = db.relationship("Role", secondary="user_roles", back_populates="users")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def has_role(self, role_name):
        return any(role.name == role_name for role in self.roles)

class Role(db.Model):
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    users = db.relationship("User", secondary="user_roles", back_populates="roles")

class UserRole(db.Model):
    __tablename__ = "user_roles"
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), primary_key=True)

class EmailVerification(db.Model):
    __tablename__ = "email_verifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    token = db.Column(db.String(120), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime)

class Contact(TimestampMixin, db.Model):
    __tablename__ = "contacts"
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    gender = db.Column(db.String(30))
    language_id = db.Column(db.Integer, db.ForeignKey("languages.id"))
    interests = db.Column(db.Text)
    speech_habits = db.Column(db.Text)
    notes = db.Column(db.Text)
    contact_type = db.Column(db.String(20), default="manual")
    linked_user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    owner = db.relationship("User", foreign_keys=[owner_id])
    linked_user = db.relationship("User", foreign_keys=[linked_user_id])
    language = db.relationship("Language")
    custom_fields = db.relationship("ContactField", back_populates="contact", cascade="all, delete-orphan")

class ContactField(db.Model):
    __tablename__ = "contact_fields"
    id = db.Column(db.Integer, primary_key=True)
    contact_id = db.Column(db.Integer, db.ForeignKey("contacts.id"), nullable=False)
    field_name = db.Column(db.String(120), nullable=False)
    field_value = db.Column(db.Text)
    contact = db.relationship("Contact", back_populates="custom_fields")

class PreparationSession(TimestampMixin, db.Model):
    __tablename__ = "preparation_sessions"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    contact_id = db.Column(db.Integer, db.ForeignKey("contacts.id"))
    transcript_text = db.Column(db.Text)
    corrected_text = db.Column(db.Text)
    corrections_json = db.Column(db.JSON)

class ConversationSession(TimestampMixin, db.Model):
    __tablename__ = "conversation_sessions"
    id = db.Column(db.Integer, primary_key=True)
    host_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    guest_email = db.Column(db.String(255))
    guest_user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    access_code = db.Column(db.String(12), unique=True)
    status = db.Column(db.String(30), default="scheduled")
    starts_at = db.Column(db.DateTime)

class Message(TimestampMixin, db.Model):
    __tablename__ = "messages"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("conversation_sessions.id"), nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    body = db.Column(db.Text, nullable=False)
    translated_text = db.Column(db.Text)

class SessionFeedback(db.Model):
    __tablename__ = "session_feedback"
    id = db.Column(db.Integer, primary_key=True)
    conversation_session_id = db.Column(db.Integer, db.ForeignKey("conversation_sessions.id"), nullable=False)
    from_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    to_user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    to_email = db.Column(db.String(255))
    fluency_score = db.Column(db.Integer, nullable=False)
    clarity_score = db.Column(db.Integer, nullable=False)
    grammar_score = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tags = db.relationship("SessionFeedbackTagMap", back_populates="feedback", cascade="all, delete-orphan")


class FeedbackTag(db.Model):
    __tablename__ = "feedback_tags"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), nullable=False, unique=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(30), nullable=False, default="advice")
    target_type = db.Column(db.String(20), nullable=False, default="peer")


class SessionFeedbackTagMap(db.Model):
    __tablename__ = "session_feedback_tag_map"
    feedback_id = db.Column(db.Integer, db.ForeignKey("session_feedback.id"), primary_key=True)
    tag_id = db.Column(db.Integer, db.ForeignKey("feedback_tags.id"), primary_key=True)
    weight = db.Column(db.Integer, default=1)

    feedback = db.relationship("SessionFeedback", back_populates="tags")
    tag = db.relationship("FeedbackTag")

class RuntimeSetting(db.Model):
    __tablename__ = "runtime_settings"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), nullable=False, unique=True)
    value = db.Column(db.String(20), nullable=False, default="false")
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class InteractionLog(TimestampMixin, db.Model):
    __tablename__ = "interaction_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(120), nullable=False)
    payload = db.Column(db.JSON)

class AiSetting(TimestampMixin, db.Model):
    __tablename__ = "ai_settings"
    id = db.Column(db.Integer, primary_key=True)
    base_url = db.Column(db.String(255), nullable=False)
    api_key = db.Column(db.String(255), nullable=False)
    model = db.Column(db.String(120), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)


class WhisperSetting(TimestampMixin, db.Model):
    __tablename__ = "whisper_settings"
    id = db.Column(db.Integer, primary_key=True)
    base_url = db.Column(db.String(255), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)


class ThemePreference(TimestampMixin, db.Model):
    __tablename__ = "theme_preferences"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    theme = db.Column(db.String(20), default="light")
    theme_palette_id = db.Column(db.Integer, db.ForeignKey("theme_palettes.id"))
    user = db.relationship("User", back_populates="theme_preference")
    palette = db.relationship("ThemePalette")


class ThemePalette(db.Model):
    __tablename__ = "theme_palettes"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), nullable=False, unique=True)
    name = db.Column(db.String(80), nullable=False)


class PreparationSessionVersion(TimestampMixin, db.Model):
    __tablename__ = "preparation_session_versions"
    id = db.Column(db.Integer, primary_key=True)
    preparation_session_id = db.Column(db.Integer, db.ForeignKey("preparation_sessions.id"), nullable=False)
    transcript_text = db.Column(db.Text)
    corrected_text = db.Column(db.Text)
    source = db.Column(db.String(40), default="manual")


class LearningFragment(TimestampMixin, db.Model):
    __tablename__ = "learning_fragments"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    text = db.Column(db.Text, nullable=False)
    topic = db.Column(db.String(120))
    weight = db.Column(db.Float, default=1.0)
    last_used_at = db.Column(db.DateTime)


class LearningGoal(TimestampMixin, db.Model):
    __tablename__ = "learning_goals"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    goal_type = db.Column(db.String(40), nullable=False, default="custom")
    target_value = db.Column(db.Integer)
    deadline_at = db.Column(db.DateTime)
    status = db.Column(db.String(30), nullable=False, default="active")


class GoalTask(TimestampMixin, db.Model):
    __tablename__ = "goal_tasks"
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey("learning_goals.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    due_at = db.Column(db.DateTime)
    priority = db.Column(db.Integer, default=2)
    status = db.Column(db.String(30), nullable=False, default="todo")


class TaskCompletion(db.Model):
    __tablename__ = "task_completions"
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("goal_tasks.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    completed_at = db.Column(db.DateTime, default=datetime.utcnow)
    evidence_type = db.Column(db.String(30), nullable=False, default="manual")
    conversation_session_id = db.Column(db.Integer, db.ForeignKey("conversation_sessions.id"))
    preparation_session_id = db.Column(db.Integer, db.ForeignKey("preparation_sessions.id"))
    notes = db.Column(db.Text)


class GoalMetric(db.Model):
    __tablename__ = "goal_metrics"
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey("learning_goals.id"), nullable=False)
    metric_date = db.Column(db.Date, nullable=False)
    metric_name = db.Column(db.String(80), nullable=False)
    metric_value = db.Column(db.Float, nullable=False, default=0.0)


class StudyPreference(TimestampMixin, db.Model):
    __tablename__ = "study_preferences"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    card_provider = db.Column(db.String(20), nullable=False, default="site")


class VocabularyItem(TimestampMixin, db.Model):
    __tablename__ = "vocabulary_items"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    language_id = db.Column(db.Integer, db.ForeignKey("languages.id"))
    term = db.Column(db.String(255), nullable=False)
    translation = db.Column(db.String(255), nullable=False)
    example_sentence = db.Column(db.Text)
    source_type = db.Column(db.String(30), nullable=False, default="manual")
    source_message_id = db.Column(db.Integer, db.ForeignKey("messages.id"))
    source_prep_session_id = db.Column(db.Integer, db.ForeignKey("preparation_sessions.id"))
    difficulty = db.Column(db.Integer, default=3)


class VocabularyTopic(TimestampMixin, db.Model):
    __tablename__ = "vocabulary_topics"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    color = db.Column(db.String(30), default="#6ea8fe")


class VocabularyTopicItem(db.Model):
    __tablename__ = "vocabulary_topic_items"
    topic_id = db.Column(db.Integer, db.ForeignKey("vocabulary_topics.id"), primary_key=True)
    vocabulary_item_id = db.Column(db.Integer, db.ForeignKey("vocabulary_items.id"), primary_key=True)


class ReviewCard(TimestampMixin, db.Model):
    __tablename__ = "review_cards"
    id = db.Column(db.Integer, primary_key=True)
    vocabulary_item_id = db.Column(db.Integer, db.ForeignKey("vocabulary_items.id"), nullable=False)
    card_state = db.Column(db.String(30), nullable=False, default="new")
    interval_days = db.Column(db.Integer, default=0)
    ease_factor = db.Column(db.Float, default=2.5)
    next_review_at = db.Column(db.DateTime)
    last_review_at = db.Column(db.DateTime)
    lapses_count = db.Column(db.Integer, default=0)

    vocabulary_item = db.relationship("VocabularyItem")


class ReviewAttempt(db.Model):
    __tablename__ = "review_attempts"
    id = db.Column(db.Integer, primary_key=True)
    review_card_id = db.Column(db.Integer, db.ForeignKey("review_cards.id"), nullable=False)
    attempted_at = db.Column(db.DateTime, default=datetime.utcnow)
    grade = db.Column(db.String(20), nullable=False)
    response_ms = db.Column(db.Integer)
    session_id = db.Column(db.Integer, db.ForeignKey("conversation_sessions.id"))

    review_card = db.relationship("ReviewCard")
