from datetime import datetime, timedelta
from types import SimpleNamespace
import csv
import io
import json
import os
import platform
import re
import secrets
import sys
from urllib.parse import quote_plus

import flask
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file, session as flask_session
from flask_login import login_user, login_required, logout_user, current_user
from flask_mail import Message
import pymysql
import requests
import sqlalchemy
from googletrans import Translator, LANGUAGES

from config import Config
from extensions import db, login_manager, mail
from models import (
    User,
    Role,
    UserRole,
    EmailVerification,
    Language,
    Contact,
    ContactField,
    PreparationSession,
    ConversationSession,
    Message as ChatMessage,
    InteractionLog,
    AiSetting,
    WhisperSetting,
    ThemePreference,
    ThemePalette,
    PreparationSessionVersion,
    LearningFragment,
    SessionFeedback,
    FeedbackTag,
    SessionFeedbackTagMap,
    RuntimeSetting,
    LearningGoal,
    GoalTask,
    TaskCompletion,
    GoalMetric,
    StudyPreference,
    VocabularyItem,
    VocabularyTopic,
    VocabularyTopicItem,
    ReviewCard,
    ReviewAttempt,
)


TRANSLATIONS = {
    "ru": {
        "title": "LingoBridge",
        "login": "Вход",
        "register": "Регистрация",
        "dashboard": "Панель",
        "contacts": "Собеседники",
        "users": "Пользователи",
        "prep": "Подготовка",
        "sessions": "Сессии",
        "admin": "Админ",
        "study": "Изучение",
        "goals": "Цели",
        "settings": "Настройки",
        "logout": "Выход",
        "site_language": "Язык сайта",
        "russian": "Русский",
        "english": "English",
        "debug_dashboard_view": "DEBUG: Данные из представления vw_user_learning_dashboard.",
        "admin_users": "Пользователи",
        "admin_name": "Имя",
        "admin_role": "Роль",
        "admin_owner": "Владелец",
        "admin_admin": "Админ",
        "admin_user": "Пользователь",
        "admin_remove_admin": "Удалить администратора",
        "admin_make_admin": "Сделать админом",
        "admin_ai_settings": "Настройки ИИ",
        "admin_save": "Сохранить",
        "admin_owner_ai_only": "Только владелец может менять настройки ИИ.",
        "admin_whisper_settings": "Whisper (faster-whisper)",
        "admin_owner_whisper_only": "Только владелец может менять настройки Whisper.",
        "admin_runtime_flags": "Runtime-переключатели",
        "admin_runtime_hint": "Изменения применяются сразу после переключения.",
        "admin_save_failed": "Не удалось обновить настройку.",
        "admin_software_info": "Информация о запуске",
        "admin_software_hint": "Видно только владельцу. Служебная информация о текущем окружении.",
    },
    "en": {
        "title": "LingoBridge",
        "login": "Login",
        "register": "Register",
        "dashboard": "Dashboard",
        "contacts": "Contacts",
        "users": "Users",
        "prep": "Preparation",
        "sessions": "Sessions",
        "admin": "Admin",
        "study": "Study",
        "goals": "Goals",
        "settings": "Settings",
        "logout": "Logout",
        "site_language": "Site language",
        "russian": "Русский",
        "english": "English",
        "debug_dashboard_view": "DEBUG: Data comes from vw_user_learning_dashboard view.",
        "admin_users": "Users",
        "admin_name": "Name",
        "admin_role": "Role",
        "admin_owner": "Owner",
        "admin_admin": "Admin",
        "admin_user": "User",
        "admin_remove_admin": "Remove admin",
        "admin_make_admin": "Make admin",
        "admin_ai_settings": "AI settings",
        "admin_save": "Save",
        "admin_owner_ai_only": "Only the owner can change AI settings.",
        "admin_whisper_settings": "Whisper (faster-whisper)",
        "admin_owner_whisper_only": "Only the owner can change Whisper settings.",
        "admin_runtime_flags": "Runtime flags",
        "admin_runtime_hint": "Changes are applied immediately after toggling.",
        "admin_save_failed": "Failed to update the setting.",
        "admin_software_info": "Runtime software info",
        "admin_software_hint": "Visible only to the owner. Service details about current environment.",
    },
}

CANONICAL_LANGUAGE_NAMES = {
    "ru": "Русский",
    "en": "English",
    "de": "Deutsch",
    "fr": "Français",
    "es": "Español",
    "it": "Italiano",
    "pt": "Português",
    "zh": "中文",
    "ja": "日本語",
    "ko": "한국어",
}

ROOM_PRESENCE_TTL_SECONDS = 90
ACTIVE_ROOM_PARTICIPANTS = {}
ROOM_SIGNAL_EVENTS = {}
ROOM_CHAT_MESSAGES = {}
ROOM_CHAT_SEQ = {}
ROOM_CALL_STATES = {}
TRANSLATOR = Translator()

THEME_PALETTES = [
    {"code": "default", "name": "Тема по умолчанию"},
    {"code": "peach", "name": "Персиковый"},
    {"code": "mint", "name": "Мятный"},
    {"code": "lavender", "name": "Лавандовый"},
    {"code": "sunset", "name": "Закатный"},
    {"code": "ocean", "name": "Океан"},
    {"code": "forest", "name": "Лесной"},
]

DEFAULT_FEEDBACK_TAGS = [
    {"code": "ACTIVE_LISTENING_PEER", "name": "Активно слушает", "category": "strength", "target_type": "peer"},
    {"code": "PRONUNCIATION_PEER", "name": "Произношение", "category": "issue", "target_type": "peer"},
    {"code": "VOCAB_RANGE_PEER", "name": "Словарный запас", "category": "advice", "target_type": "peer"},
    {"code": "PACING_PEER", "name": "Темп речи", "category": "advice", "target_type": "peer"},
    {"code": "CLEAR_EXPLANATIONS_PEER", "name": "Четко объясняет", "category": "strength", "target_type": "peer"},
    {"code": "ACTIVE_LISTENING_SELF", "name": "Активно слушал(а)", "category": "strength", "target_type": "self"},
    {"code": "FLUENCY_SELF", "name": "Беглость", "category": "advice", "target_type": "self"},
    {"code": "GRAMMAR_SELF", "name": "Грамматика", "category": "issue", "target_type": "self"},
    {"code": "CLEAR_SPEECH_SELF", "name": "Понятно излагал(а)", "category": "strength", "target_type": "self"},
    {"code": "CONFIDENCE_SELF", "name": "Уверенность", "category": "advice", "target_type": "self"},
]

RUNTIME_FLAGS_INFO = {
    "MAIL_DEBUG": {
        "ru": "Если включено — письмо подтверждения не отправляется, а ссылка показывается в интерфейсе.",
        "en": "If enabled, verification email is not sent and verification link is shown in the UI.",
    },
    "EXTERNAL_DEBUG": {
        "ru": "Если включено — показываются расширенные ошибки/логи внешних сервисов (AI/Whisper/перевод).",
        "en": "If enabled, extended errors/logs of external services are shown (AI/Whisper/translation).",
    },
}

FEEDBACK_TAG_TRANSLATIONS = {
    "ACTIVE_LISTENING_PEER": {"ru": "Активно слушает", "en": "Active listening"},
    "PRONUNCIATION_PEER": {"ru": "Произношение", "en": "Pronunciation"},
    "VOCAB_RANGE_PEER": {"ru": "Словарный запас", "en": "Vocabulary range"},
    "PACING_PEER": {"ru": "Темп речи", "en": "Speech pacing"},
    "CLEAR_EXPLANATIONS_PEER": {"ru": "Четко объясняет", "en": "Clear explanations"},
    "ACTIVE_LISTENING_SELF": {"ru": "Активно слушал(а)", "en": "Active listening"},
    "FLUENCY_SELF": {"ru": "Беглость", "en": "Fluency"},
    "GRAMMAR_SELF": {"ru": "Грамматика", "en": "Grammar"},
    "CLEAR_SPEECH_SELF": {"ru": "Понятно излагал(а)", "en": "Clear speech"},
    "CONFIDENCE_SELF": {"ru": "Уверенность", "en": "Confidence"},
}

PALETTE_NAME_TRANSLATIONS = {
    "default": {"ru": "Тема по умолчанию", "en": "Default"},
    "peach": {"ru": "Персиковый", "en": "Peach"},
    "mint": {"ru": "Мятный", "en": "Mint"},
    "lavender": {"ru": "Лавандовый", "en": "Lavender"},
    "sunset": {"ru": "Закатный", "en": "Sunset"},
    "ocean": {"ru": "Океан", "en": "Ocean"},
    "forest": {"ru": "Лесной", "en": "Forest"},
}


def _default_palette_options():
    return [SimpleNamespace(code=palette["code"], name=palette["name"]) for palette in THEME_PALETTES]


def _theme_palette_codes():
    return {palette["code"] for palette in THEME_PALETTES}


def _sync_theme_palettes():
    for palette in THEME_PALETTES:
        existing = ThemePalette.query.filter_by(code=palette["code"]).first()
        if not existing:
            db.session.add(ThemePalette(code=palette["code"], name=palette["name"]))
        elif existing.name != palette["name"]:
            existing.name = palette["name"]
    db.session.flush()


def _get_theme_palettes_for_settings():
    try:
        _sync_theme_palettes()
        db.session.commit()
        palettes = ThemePalette.query.order_by(ThemePalette.id.asc()).all()
        if palettes:
            return palettes
    except Exception:
        db.session.rollback()
    return _default_palette_options()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_message = "Пожалуйста, войдите, чтобы открыть эту страницу."
    login_manager.login_message_category = "info"
    mail.init_app(app)

    with app.app_context():
        try:
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS theme_palettes (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      code VARCHAR(40) NOT NULL UNIQUE,
                      name VARCHAR(80) NOT NULL
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS room_message_reactions (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      access_code VARCHAR(12) NOT NULL,
                      room_message_id INT NOT NULL,
                      participant_email VARCHAR(255) NOT NULL,
                      emoji VARCHAR(16) NOT NULL,
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      UNIQUE KEY uq_room_reaction_user (access_code, room_message_id, participant_email, emoji),
                      INDEX idx_room_reactions_message (access_code, room_message_id)
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS study_preferences (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      user_id INT NOT NULL UNIQUE,
                      card_provider VARCHAR(20) NOT NULL DEFAULT 'site',
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS vocabulary_items (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      user_id INT NOT NULL,
                      language_id INT NULL,
                      term VARCHAR(255) NOT NULL,
                      translation VARCHAR(255) NOT NULL,
                      example_sentence TEXT,
                      source_type VARCHAR(30) NOT NULL DEFAULT 'manual',
                      source_message_id INT NULL,
                      source_prep_session_id INT NULL,
                      difficulty TINYINT DEFAULT 3,
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      UNIQUE KEY uq_vocab_user_term (user_id, term),
                      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                      FOREIGN KEY (language_id) REFERENCES languages(id) ON DELETE SET NULL,
                      FOREIGN KEY (source_message_id) REFERENCES messages(id) ON DELETE SET NULL,
                      FOREIGN KEY (source_prep_session_id) REFERENCES preparation_sessions(id) ON DELETE SET NULL
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS review_cards (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      vocabulary_item_id INT NOT NULL,
                      card_state VARCHAR(30) NOT NULL DEFAULT 'new',
                      interval_days INT DEFAULT 0,
                      ease_factor DOUBLE DEFAULT 2.5,
                      next_review_at DATETIME,
                      last_review_at DATETIME,
                      lapses_count INT DEFAULT 0,
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      FOREIGN KEY (vocabulary_item_id) REFERENCES vocabulary_items(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS review_attempts (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      review_card_id INT NOT NULL,
                      attempted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                      grade VARCHAR(20) NOT NULL,
                      response_ms INT NULL,
                      session_id INT NULL,
                      FOREIGN KEY (review_card_id) REFERENCES review_cards(id) ON DELETE CASCADE,
                      FOREIGN KEY (session_id) REFERENCES conversation_sessions(id) ON DELETE SET NULL
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS vocabulary_topics (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      user_id INT NOT NULL,
                      name VARCHAR(120) NOT NULL,
                      color VARCHAR(30) DEFAULT '#6ea8fe',
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      UNIQUE KEY uq_vocab_topic_user_name (user_id, name),
                      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS vocabulary_topic_items (
                      topic_id INT NOT NULL,
                      vocabulary_item_id INT NOT NULL,
                      PRIMARY KEY (topic_id, vocabulary_item_id),
                      FOREIGN KEY (topic_id) REFERENCES vocabulary_topics(id) ON DELETE CASCADE,
                      FOREIGN KEY (vocabulary_item_id) REFERENCES vocabulary_items(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS learning_goals (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      user_id INT NOT NULL,
                      title VARCHAR(255) NOT NULL,
                      goal_type VARCHAR(40) NOT NULL DEFAULT 'custom',
                      target_value INT NULL,
                      deadline_at DATETIME NULL,
                      status VARCHAR(30) NOT NULL DEFAULT 'active',
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS goal_tasks (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      goal_id INT NOT NULL,
                      title VARCHAR(255) NOT NULL,
                      description TEXT,
                      due_at DATETIME NULL,
                      priority TINYINT DEFAULT 2,
                      status VARCHAR(30) NOT NULL DEFAULT 'todo',
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      FOREIGN KEY (goal_id) REFERENCES learning_goals(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS task_completions (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      task_id INT NOT NULL,
                      user_id INT NOT NULL,
                      completed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                      evidence_type VARCHAR(30) NOT NULL DEFAULT 'manual',
                      conversation_session_id INT NULL,
                      preparation_session_id INT NULL,
                      notes TEXT,
                      FOREIGN KEY (task_id) REFERENCES goal_tasks(id) ON DELETE CASCADE,
                      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                      FOREIGN KEY (conversation_session_id) REFERENCES conversation_sessions(id) ON DELETE SET NULL,
                      FOREIGN KEY (preparation_session_id) REFERENCES preparation_sessions(id) ON DELETE SET NULL
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS goal_metrics (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      goal_id INT NOT NULL,
                      metric_date DATE NOT NULL,
                      metric_name VARCHAR(80) NOT NULL,
                      metric_value DECIMAL(10,2) NOT NULL DEFAULT 0,
                      UNIQUE KEY uq_goal_metric_day (goal_id, metric_date, metric_name),
                      FOREIGN KEY (goal_id) REFERENCES learning_goals(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS runtime_settings (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      `key` VARCHAR(80) NOT NULL UNIQUE,
                      `value` VARCHAR(20) NOT NULL DEFAULT 'false',
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                    )
                    """
                )
            )
            column_exists = db.session.execute(
                db.text(
                    """
                    SELECT COUNT(*) AS c
                    FROM information_schema.columns
                    WHERE table_schema = DATABASE()
                      AND table_name = 'theme_preferences'
                      AND column_name = 'theme_palette_id'
                    """
                )
            ).scalar()
            if not column_exists:
                db.session.execute(
                    db.text(
                        """
                        ALTER TABLE theme_preferences
                        ADD COLUMN theme_palette_id INT NULL
                        """
                    )
                )
            starts_at_exists = db.session.execute(
                db.text(
                    """
                    SELECT COUNT(*) AS c
                    FROM information_schema.columns
                    WHERE table_schema = DATABASE()
                      AND table_name = 'conversation_sessions'
                      AND column_name = 'starts_at'
                    """
                )
            ).scalar()
            if not starts_at_exists:
                db.session.execute(
                    db.text(
                        """
                        ALTER TABLE conversation_sessions
                        ADD COLUMN starts_at DATETIME NULL
                        """
                    )
                )
            guest_user_id_exists = db.session.execute(
                db.text(
                    """
                    SELECT COUNT(*) AS c
                    FROM information_schema.columns
                    WHERE table_schema = DATABASE()
                      AND table_name = 'conversation_sessions'
                      AND column_name = 'guest_user_id'
                    """
                )
            ).scalar()
            if not guest_user_id_exists:
                db.session.execute(
                    db.text(
                        """
                        ALTER TABLE conversation_sessions
                        ADD COLUMN guest_user_id INT NULL
                        """
                    )
                )
            guest_user_fk_exists = db.session.execute(
                db.text(
                    """
                    SELECT COUNT(*) AS c
                    FROM information_schema.referential_constraints
                    WHERE constraint_schema = DATABASE()
                      AND table_name = 'conversation_sessions'
                      AND constraint_name = 'fk_conversation_sessions_guest_user'
                    """
                )
            ).scalar()
            if not guest_user_fk_exists:
                db.session.execute(
                    db.text(
                        """
                        ALTER TABLE conversation_sessions
                        ADD CONSTRAINT fk_conversation_sessions_guest_user
                        FOREIGN KEY (guest_user_id) REFERENCES users(id) ON DELETE SET NULL
                        """
                    )
                )
            user_gender_exists = db.session.execute(
                db.text(
                    """
                    SELECT COUNT(*) AS c
                    FROM information_schema.columns
                    WHERE table_schema = DATABASE()
                      AND table_name = 'users'
                      AND column_name = 'gender'
                    """
                )
            ).scalar()
            if not user_gender_exists:
                db.session.execute(db.text("ALTER TABLE users ADD COLUMN gender VARCHAR(30) NULL"))
            contact_language_exists = db.session.execute(
                db.text(
                    """
                    SELECT COUNT(*) AS c
                    FROM information_schema.columns
                    WHERE table_schema = DATABASE()
                      AND table_name = 'contacts'
                      AND column_name = 'language_id'
                    """
                )
            ).scalar()
            if not contact_language_exists:
                db.session.execute(db.text("ALTER TABLE contacts ADD COLUMN language_id INT NULL"))
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS preparation_session_versions (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      preparation_session_id INT NOT NULL,
                      transcript_text TEXT,
                      corrected_text TEXT,
                      source VARCHAR(40) DEFAULT 'manual',
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      FOREIGN KEY (preparation_session_id) REFERENCES preparation_sessions(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS learning_fragments (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      user_id INT NOT NULL,
                      text TEXT NOT NULL,
                      topic VARCHAR(120),
                      weight DOUBLE DEFAULT 1.0,
                      last_used_at DATETIME,
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS session_feedback (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      conversation_session_id INT NOT NULL,
                      from_user_id INT NOT NULL,
                      to_user_id INT NULL,
                      to_email VARCHAR(255),
                      fluency_score TINYINT NOT NULL,
                      clarity_score TINYINT NOT NULL,
                      grammar_score TINYINT NOT NULL,
                      comment TEXT,
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      CONSTRAINT uq_session_feedback_author UNIQUE (conversation_session_id, from_user_id),
                      FOREIGN KEY (conversation_session_id) REFERENCES conversation_sessions(id) ON DELETE CASCADE,
                      FOREIGN KEY (from_user_id) REFERENCES users(id) ON DELETE CASCADE,
                      FOREIGN KEY (to_user_id) REFERENCES users(id) ON DELETE SET NULL
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS feedback_tags (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      code VARCHAR(40) NOT NULL UNIQUE,
                      name VARCHAR(120) NOT NULL,
                      category VARCHAR(30) NOT NULL DEFAULT 'advice',
                      target_type VARCHAR(20) NOT NULL DEFAULT 'peer'
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS session_feedback_tag_map (
                      feedback_id INT NOT NULL,
                      tag_id INT NOT NULL,
                      weight SMALLINT DEFAULT 1,
                      PRIMARY KEY (feedback_id, tag_id),
                      FOREIGN KEY (feedback_id) REFERENCES session_feedback(id) ON DELETE CASCADE,
                      FOREIGN KEY (tag_id) REFERENCES feedback_tags(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            target_type_exists = db.session.execute(
                db.text(
                    """
                    SELECT COUNT(*) AS c
                    FROM information_schema.columns
                    WHERE table_schema = DATABASE()
                      AND table_name = 'feedback_tags'
                      AND column_name = 'target_type'
                    """
                )
            ).scalar()
            if not target_type_exists:
                db.session.execute(
                    db.text(
                        """
                        ALTER TABLE feedback_tags
                        ADD COLUMN target_type VARCHAR(20) NOT NULL DEFAULT 'peer'
                        """
                    )
                )
            index_exists = db.session.execute(
                db.text(
                    """
                    SELECT COUNT(*) AS c
                    FROM information_schema.statistics
                    WHERE table_schema = DATABASE()
                      AND table_name = 'learning_fragments'
                      AND index_name = 'idx_learning_fragments_user_topic_weight'
                    """
                )
            ).scalar()
            if not index_exists:
                db.session.execute(
                    db.text(
                        """
                        CREATE INDEX idx_learning_fragments_user_topic_weight
                        ON learning_fragments(user_id, topic, weight)
                        """
                    )
                )
            db.session.execute(db.text("DROP TRIGGER IF EXISTS trg_validate_session_feedback_insert"))
            db.session.execute(
                db.text(
                    """
                    CREATE TRIGGER trg_validate_session_feedback_insert
                    BEFORE INSERT ON session_feedback
                    FOR EACH ROW
                    BEGIN
                      IF NEW.fluency_score < 1 OR NEW.fluency_score > 10
                         OR NEW.clarity_score < 1 OR NEW.clarity_score > 10
                         OR NEW.grammar_score < 1 OR NEW.grammar_score > 10 THEN
                        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Feedback scores must be between 1 and 10';
                      END IF;
                      IF NEW.to_user_id IS NOT NULL AND NEW.from_user_id = NEW.to_user_id THEN
                        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Self-feedback is forbidden';
                      END IF;
                    END
                    """
                )
            )
            db.session.execute(db.text("DROP TRIGGER IF EXISTS trg_validate_session_feedback_update"))
            db.session.execute(
                db.text(
                    """
                    CREATE TRIGGER trg_validate_session_feedback_update
                    BEFORE UPDATE ON session_feedback
                    FOR EACH ROW
                    BEGIN
                      IF NEW.fluency_score < 1 OR NEW.fluency_score > 10
                         OR NEW.clarity_score < 1 OR NEW.clarity_score > 10
                         OR NEW.grammar_score < 1 OR NEW.grammar_score > 10 THEN
                        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Feedback scores must be between 1 and 10';
                      END IF;
                      IF NEW.to_user_id IS NOT NULL AND NEW.from_user_id = NEW.to_user_id THEN
                        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Self-feedback is forbidden';
                      END IF;
                    END
                    """
                )
            )
            db.session.execute(db.text("DROP TRIGGER IF EXISTS trg_task_completion_goal_progress"))
            db.session.execute(
                db.text(
                    """
                    CREATE TRIGGER trg_task_completion_goal_progress
                    AFTER INSERT ON task_completions
                    FOR EACH ROW
                    BEGIN
                      UPDATE goal_tasks
                      SET status = 'done', updated_at = CURRENT_TIMESTAMP
                      WHERE id = NEW.task_id AND status <> 'done';

                      UPDATE learning_goals lg
                      JOIN goal_tasks gt ON gt.goal_id = lg.id
                      SET lg.status = CASE
                        WHEN NOT EXISTS (
                          SELECT 1 FROM goal_tasks t
                          WHERE t.goal_id = lg.id AND t.status <> 'done'
                        ) THEN 'completed'
                        ELSE lg.status
                      END
                      WHERE gt.id = NEW.task_id;
                    END
                    """
                )
            )
            db.session.execute(db.text("DROP TRIGGER IF EXISTS trg_create_review_card_from_vocab"))
            db.session.execute(
                db.text(
                    """
                    CREATE TRIGGER trg_create_review_card_from_vocab
                    AFTER INSERT ON vocabulary_items
                    FOR EACH ROW
                    BEGIN
                      INSERT INTO review_cards (
                        vocabulary_item_id, card_state, interval_days, ease_factor, next_review_at
                      )
                      SELECT NEW.id, 'new', 0, 2.5, CURRENT_TIMESTAMP
                      FROM DUAL
                      WHERE NOT EXISTS (
                        SELECT 1 FROM review_cards rc WHERE rc.vocabulary_item_id = NEW.id
                      );
                    END
                    """
                )
            )
            db.session.execute(db.text("DROP PROCEDURE IF EXISTS sp_schedule_next_review"))
            db.session.execute(
                db.text(
                    """
                    CREATE PROCEDURE sp_schedule_next_review(IN p_card_id INT, IN p_grade VARCHAR(20))
                    BEGIN
                      UPDATE review_cards
                      SET
                        card_state = CASE
                          WHEN p_grade = 'again' THEN 'relearning'
                          WHEN p_grade = 'hard' AND interval_days = 0 THEN 'learning'
                          ELSE 'review'
                        END,
                        lapses_count = CASE WHEN p_grade = 'again' THEN lapses_count + 1 ELSE lapses_count END,
                        interval_days = CASE
                          WHEN p_grade = 'again' THEN 1
                          WHEN p_grade = 'hard' THEN IF(interval_days > 0, GREATEST(1, FLOOR(interval_days * 1.2)), 2)
                          WHEN p_grade = 'easy' THEN IF(interval_days > 0, GREATEST(3, FLOOR(interval_days * ease_factor * 1.3)), 4)
                          ELSE IF(interval_days > 0, GREATEST(2, FLOOR(interval_days * ease_factor)), 3)
                        END,
                        ease_factor = CASE
                          WHEN p_grade = 'again' THEN GREATEST(1.3, ease_factor - 0.2)
                          WHEN p_grade = 'hard' THEN GREATEST(1.3, ease_factor - 0.05)
                          WHEN p_grade = 'easy' THEN LEAST(3.5, ease_factor + 0.1)
                          ELSE ease_factor
                        END,
                        last_review_at = CURRENT_TIMESTAMP,
                        next_review_at = DATE_ADD(
                          CURRENT_TIMESTAMP,
                          INTERVAL (
                            CASE
                              WHEN p_grade = 'again' THEN 1
                              WHEN p_grade = 'hard' THEN IF(interval_days > 0, GREATEST(1, FLOOR(interval_days * 1.2)), 2)
                              WHEN p_grade = 'easy' THEN IF(interval_days > 0, GREATEST(3, FLOOR(interval_days * ease_factor * 1.3)), 4)
                              ELSE IF(interval_days > 0, GREATEST(2, FLOOR(interval_days * ease_factor)), 3)
                            END
                          ) DAY
                        )
                      WHERE id = p_card_id;
                    END
                    """
                )
            )
            db.session.execute(db.text("DROP VIEW IF EXISTS vw_user_learning_dashboard"))
            db.session.execute(
                db.text(
                    """
                    CREATE VIEW vw_user_learning_dashboard AS
                    SELECT
                      u.id AS user_id,
                      COALESCE(goal_stats.active_goals, 0) AS active_goals,
                      COALESCE(goal_stats.goal_completion_pct, 0) AS goal_completion_pct,
                      COALESCE(feedback_stats.avg_feedback_score, 0) AS avg_feedback_score,
                      COALESCE(vocab_stats.vocabulary_size, 0) AS vocabulary_size,
                      COALESCE(review_stats.overdue_cards, 0) AS overdue_cards
                    FROM users u
                    LEFT JOIN (
                      SELECT
                        lg.user_id,
                        SUM(CASE WHEN lg.status = 'active' THEN 1 ELSE 0 END) AS active_goals,
                        AVG(
                          CASE
                            WHEN gt_stats.total_tasks > 0 THEN (gt_stats.done_tasks * 100.0 / gt_stats.total_tasks)
                            ELSE 0
                          END
                        ) AS goal_completion_pct
                      FROM learning_goals lg
                      LEFT JOIN (
                        SELECT
                          gt.goal_id,
                          COUNT(*) AS total_tasks,
                          SUM(CASE WHEN gt.status = 'done' THEN 1 ELSE 0 END) AS done_tasks
                        FROM goal_tasks gt
                        GROUP BY gt.goal_id
                      ) gt_stats ON gt_stats.goal_id = lg.id
                      GROUP BY lg.user_id
                    ) goal_stats ON goal_stats.user_id = u.id
                    LEFT JOIN (
                      SELECT
                        sf.to_user_id AS user_id,
                        AVG((sf.fluency_score + sf.clarity_score + sf.grammar_score) / 3.0) AS avg_feedback_score
                      FROM session_feedback sf
                      WHERE sf.to_user_id IS NOT NULL
                      GROUP BY sf.to_user_id
                    ) feedback_stats ON feedback_stats.user_id = u.id
                    LEFT JOIN (
                      SELECT vi.user_id, COUNT(*) AS vocabulary_size
                      FROM vocabulary_items vi
                      GROUP BY vi.user_id
                    ) vocab_stats ON vocab_stats.user_id = u.id
                    LEFT JOIN (
                      SELECT
                        vi.user_id,
                        SUM(
                          CASE
                            WHEN rc.next_review_at IS NULL OR rc.next_review_at <= CURRENT_TIMESTAMP THEN 1
                            ELSE 0
                          END
                        ) AS overdue_cards
                      FROM review_cards rc
                      JOIN vocabulary_items vi ON vi.id = rc.vocabulary_item_id
                      GROUP BY vi.user_id
                    ) review_stats ON review_stats.user_id = u.id
                    """
                )
            )
            try:
                db.session.execute(db.text("SET GLOBAL event_scheduler = ON"))
            except Exception:
                pass
            db.session.execute(db.text("DROP EVENT IF EXISTS ev_mark_overdue_tasks"))
            db.session.execute(
                db.text(
                    """
                    CREATE EVENT ev_mark_overdue_tasks
                    ON SCHEDULE EVERY 1 DAY
                    STARTS CURRENT_TIMESTAMP + INTERVAL 1 DAY
                    DO
                    BEGIN
                      UPDATE goal_tasks gt
                      JOIN learning_goals lg ON lg.id = gt.goal_id
                      SET gt.status = 'skipped'
                      WHERE gt.status IN ('todo', 'in_progress')
                        AND gt.due_at IS NOT NULL
                        AND gt.due_at < CURRENT_TIMESTAMP
                        AND lg.status <> 'archived';

                      INSERT INTO interaction_logs(user_id, action, payload)
                      SELECT
                        NULL,
                        'ev_mark_overdue_tasks',
                        JSON_OBJECT('affected', ROW_COUNT(), 'executed_at', DATE_FORMAT(NOW(), '%Y-%m-%d %H:%i:%s'));
                    END
                    """
                )
            )
            db.session.commit()
            _sync_theme_palettes()
            for tag in DEFAULT_FEEDBACK_TAGS:
                existing = FeedbackTag.query.filter_by(code=tag["code"]).first()
                if not existing:
                    db.session.add(
                        FeedbackTag(
                            code=tag["code"],
                            name=tag["name"],
                            category=tag["category"],
                            target_type=tag["target_type"],
                        )
                    )
                else:
                    existing.name = tag["name"]
                    existing.category = tag["category"]
                    existing.target_type = tag["target_type"]
            for key in RUNTIME_FLAGS_INFO.keys():
                runtime_item = RuntimeSetting.query.filter_by(key=key).first()
                if runtime_item:
                    app.config[key] = str(runtime_item.value).lower() == "true"
            db.session.commit()
        except Exception:
            db.session.rollback()

    with app.app_context():
        try:
            site_language_column = db.session.execute(
                db.text(
                    """
                    SELECT COUNT(*) AS cnt
                    FROM information_schema.COLUMNS
                    WHERE TABLE_SCHEMA = DATABASE()
                      AND TABLE_NAME = 'users'
                      AND COLUMN_NAME = 'site_language'
                    """
                )
            ).scalar()
            if not site_language_column:
                db.session.execute(
                    db.text("ALTER TABLE users ADD COLUMN site_language VARCHAR(10) DEFAULT 'ru'")
                )
                db.session.commit()
        except Exception:
            db.session.rollback()

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    @app.context_processor
    def inject_globals():
        language = "ru"
        theme = request.cookies.get("theme", "light")
        palette = "default"
        if current_user.is_authenticated:
            language = (current_user.site_language or "ru").strip().lower()
            if current_user.theme_preference:
                theme = current_user.theme_preference.theme
                if current_user.theme_preference.palette:
                    palette = current_user.theme_preference.palette.code
        else:
            language = (request.cookies.get("site_language") or "ru").strip().lower()
        if language not in TRANSLATIONS:
            language = "ru"
        def _tr(ru_text, en_text=None):
            if language == "en":
                return en_text if en_text is not None else ru_text
            return ru_text
        def _tag_name(tag_obj):
            if not tag_obj:
                return ""
            translated = FEEDBACK_TAG_TRANSLATIONS.get((tag_obj.code or "").strip())
            if translated:
                return translated.get(language, translated.get("ru", tag_obj.name))
            normalized_name = (tag_obj.name or "").strip().lower()
            for tag_translation in FEEDBACK_TAG_TRANSLATIONS.values():
                if normalized_name == (tag_translation.get("ru") or "").strip().lower():
                    return tag_translation.get(language, tag_translation.get("ru", tag_obj.name))
            return tag_obj.name
        def _palette_name(palette_obj):
            if not palette_obj:
                return ""
            translated = PALETTE_NAME_TRANSLATIONS.get((palette_obj.code or "").strip())
            if translated:
                return translated.get(language, translated.get("ru", palette_obj.name))
            return palette_obj.name
        return {
            "t": TRANSLATIONS.get(language, TRANSLATIONS["ru"]),
            "language": language,
            "tr": _tr,
            "tag_name": _tag_name,
            "palette_name": _palette_name,
            "language_display_name": _language_display_name,
            "contact_language": _contact_language,
            "gender_display": _gender_display,
            "theme": theme,
            "palette": palette,
            "external_debug": _external_debug_enabled(),
            "card_provider": _current_card_provider() if current_user.is_authenticated else "site",
        }

    def _get_site_language():
        if current_user.is_authenticated:
            preferred = (current_user.site_language or "ru").strip().lower()
        else:
            preferred = (request.cookies.get("site_language") or "ru").strip().lower()
        return preferred if preferred in TRANSLATIONS else "ru"

    def owner_required():
        return current_user.is_authenticated and current_user.is_owner

    def admin_required():
        return current_user.is_authenticated and (
            current_user.is_owner or current_user.has_role("admin")
        )

    def _external_debug_enabled():
        return bool(app.config.get("EXTERNAL_DEBUG", False)) and admin_required()

    def _is_valid_email(value):
        email = (value or "").strip()
        if not email or len(email) > 254 or ".." in email:
            return False
        local_part = email.rsplit("@", 1)[0] if "@" in email else ""
        if not local_part or len(local_part) > 64 or local_part.startswith(".") or local_part.endswith("."):
            return False
        return bool(
            re.fullmatch(
                r"[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,63}",
                email,
                flags=re.IGNORECASE,
            )
        )

    def _email_exists(email, exclude_user_id=None):
        query = User.query.filter(db.func.lower(User.email) == (email or "").strip().lower())
        if exclude_user_id is not None:
            query = query.filter(User.id != exclude_user_id)
        return query.first() is not None

    def _username_exists(username, exclude_user_id=None):
        query = User.query.filter(db.func.lower(User.username) == (username or "").strip().lower())
        if exclude_user_id is not None:
            query = query.filter(User.id != exclude_user_id)
        return query.first() is not None

    def _parse_ai_cards_content(content):
        if not content:
            return []
        normalized = content.strip()
        fence_match = re.search(r"```(?:json)?\s*(.*?)\s*```", normalized, flags=re.DOTALL)
        if fence_match:
            normalized = fence_match.group(1).strip()
        parsed = json.loads(normalized)
        cards = parsed.get("cards", []) if isinstance(parsed, dict) else parsed
        return cards if isinstance(cards, list) else []

    def _normalize_tags(tags):
        if isinstance(tags, list):
            return [str(tag).strip() for tag in tags if str(tag).strip()]
        if isinstance(tags, str):
            return [tag for tag in re.split(r"[,\s]+", tags.strip()) if tag]
        return []

    def _normalize_cards(cards):
        normalized_cards = []
        for card in cards:
            if not isinstance(card, dict):
                continue
            front = str(card.get("front", "")).strip()
            back = str(card.get("back", "")).strip()
            tags = _normalize_tags(card.get("tags"))
            if not front or not back:
                continue
            normalized_cards.append({"front": front, "back": back, "tags": tags})
        return normalized_cards

    def _get_languages_for_ui():
        languages = Language.query.order_by(Language.code.asc()).all()
        for language in languages:
            canonical_name = CANONICAL_LANGUAGE_NAMES.get((language.code or "").strip())
            if canonical_name:
                language.name = canonical_name
        return languages

    def _get_or_create_language_from_form(language_id, custom_language):
        if custom_language and custom_language.strip():
            language_code = custom_language.casefold().strip()
            existing_language = Language.query.filter_by(code=language_code).first()
            if existing_language:
                return existing_language
            custom = Language(name=custom_language.strip(), code=language_code)
            db.session.add(custom)
            db.session.flush()
            return custom
        if language_id:
            try:
                return Language.query.get(int(language_id))
            except (TypeError, ValueError):
                return None
        return None

    def _language_display_name(language):
        if not language:
            return ""
        canonical_name = CANONICAL_LANGUAGE_NAMES.get((language.code or "").strip())
        return canonical_name or language.name

    def _contact_language(contact):
        if contact.language:
            return contact.language
        if contact.linked_user and contact.linked_user.native_language:
            return contact.linked_user.native_language
        return None

    def _gender_display(value):
        return {"male": "Мужской", "female": "Женский"}.get((value or "").strip(), value or "—")

    def _sync_session_activity_status(access_code, participants=None):
        participants = participants if participants is not None else ACTIVE_ROOM_PARTICIPANTS.get(access_code, {})
        new_status = "active" if participants else "inactive"
        session_item = ConversationSession.query.filter_by(access_code=access_code).first()
        if session_item and session_item.status not in {"deleted", new_status}:
            session_item.status = new_status
            db.session.commit()
        return new_status

    def _cleanup_room_presence(access_code=None):
        now = datetime.utcnow()
        targets = [access_code] if access_code else list(ACTIVE_ROOM_PARTICIPANTS.keys())
        for code in targets:
            participants = ACTIVE_ROOM_PARTICIPANTS.get(code, {})
            stale_keys = []
            for key, payload in participants.items():
                last_seen = payload.get("last_seen")
                if not last_seen or (now - last_seen).total_seconds() > ROOM_PRESENCE_TTL_SECONDS:
                    stale_keys.append(key)
            for key in stale_keys:
                participants.pop(key, None)
            if not participants:
                ACTIVE_ROOM_PARTICIPANTS.pop(code, None)
                _sync_session_activity_status(code, {})
            else:
                ACTIVE_ROOM_PARTICIPANTS[code] = participants
                _sync_session_activity_status(code, participants)

    def _participant_key():
        if current_user.is_authenticated:
            return f"user:{current_user.id}"
        guest_token = flask_session.get("guest_token")
        if not guest_token:
            guest_token = secrets.token_hex(16)
            flask_session["guest_token"] = guest_token
        return f"guest:{guest_token}"

    def _active_participants(access_code):
        _cleanup_room_presence(access_code)
        return ACTIVE_ROOM_PARTICIPANTS.get(access_code, {})

    def _upsert_participant(access_code, email):
        participants = _active_participants(access_code)
        key = _participant_key()
        if key not in participants and len(participants) >= 2:
            return False
        participants[key] = {"email": email, "last_seen": datetime.utcnow()}
        ACTIVE_ROOM_PARTICIPANTS[access_code] = participants
        _sync_session_activity_status(access_code, participants)
        return True

    def _selectable_session_users():
        return User.query.filter(User.id != current_user.id).order_by(
            User.username.asc(),
            User.email.asc(),
        ).all()

    def _session_access_filter_for_user(user):
        user_email = (user.email or "").strip().lower()
        return sqlalchemy.or_(
            ConversationSession.host_id == user.id,
            ConversationSession.guest_user_id == user.id,
            sqlalchemy.and_(
                ConversationSession.guest_user_id.is_(None),
                db.func.lower(ConversationSession.guest_email) == user_email,
            ),
        )

    def _can_access_session_item(session_item):
        return bool(_resolve_room_identity(session_item))

    def _resolve_room_identity(session_item):
        allowed_guest_email = (session_item.guest_email or "").strip().lower()
        invited_user_id = getattr(session_item, "guest_user_id", None)
        if current_user.is_authenticated and current_user.id == session_item.host_id:
            return {
                "role": "host",
                "email": current_user.email.strip().lower(),
                "is_host": True,
                "name": (current_user.display_name or current_user.username or "").strip(),
            }
        if invited_user_id:
            if current_user.is_authenticated and current_user.id == invited_user_id:
                return {
                    "role": "guest",
                    "email": current_user.email.strip().lower(),
                    "is_host": False,
                    "name": (current_user.display_name or current_user.username or "").strip(),
                }
            return None
        if current_user.is_authenticated and current_user.email.strip().lower() == allowed_guest_email:
            return {
                "role": "guest",
                "email": allowed_guest_email,
                "is_host": False,
                "name": (current_user.display_name or current_user.username or "").strip(),
            }
        session_key = f"room_guest_email:{session_item.access_code}"
        saved_email = (flask_session.get(session_key) or "").strip().lower()
        if saved_email and saved_email == allowed_guest_email:
            fallback_name = saved_email.split("@")[0] if "@" in saved_email else "Гость"
            return {"role": "guest", "email": saved_email, "is_host": False, "name": fallback_name}
        return None

    def _normalize_language_code(value):
        if not value:
            return None
        raw = str(value).strip().lower()
        if raw in LANGUAGES:
            return raw
        for code, name in LANGUAGES.items():
            if raw == str(name).strip().lower():
                return code
        return None

    def _default_user_translation_code():
        if not current_user.is_authenticated:
            return "ru"
        if current_user.native_language and current_user.native_language.code:
            normalized = _normalize_language_code(current_user.native_language.code)
            if normalized:
                return normalized
        normalized = _normalize_language_code(current_user.ai_response_language)
        return normalized or "ru"

    def _get_user_translation_payload(access_code, message_id):
        if not current_user.is_authenticated:
            return None
        logs = InteractionLog.query.filter_by(user_id=current_user.id, action="chat_translation").all()
        for log in reversed(logs):
            payload = log.payload or {}
            if (
                isinstance(payload, dict)
                and payload.get("access_code") == access_code
                and int(payload.get("message_id", 0)) == int(message_id)
            ):
                return payload
        return None

    def _create_prep_version(prep_session, source="manual"):
        db.session.add(
            PreparationSessionVersion(
                preparation_session_id=prep_session.id,
                transcript_text=prep_session.transcript_text,
                corrected_text=prep_session.corrected_text,
                source=source,
            )
        )

    def _upsert_learning_fragment(user_id, text, topic=None):
        clean_text = (text or "").strip()
        clean_topic = (topic or "").strip() or None
        if not clean_text:
            return None
        fragment = LearningFragment.query.filter_by(
            user_id=user_id,
            text=clean_text,
            topic=clean_topic,
        ).first()
        if fragment:
            fragment.weight = (fragment.weight or 1.0) + 1.0
            fragment.last_used_at = datetime.utcnow()
            return fragment
        fragment = LearningFragment(
            user_id=user_id,
            text=clean_text,
            topic=clean_topic,
            weight=1.0,
            last_used_at=datetime.utcnow(),
        )
        db.session.add(fragment)
        return fragment

    def _top_learning_fragments(user_id, topic=None, limit=8):
        query = LearningFragment.query.filter_by(user_id=user_id)
        if topic:
            query = query.filter(
                (LearningFragment.topic == topic) | (LearningFragment.topic.is_(None))
            )
        return query.order_by(
            LearningFragment.weight.desc(),
            LearningFragment.last_used_at.desc(),
        ).limit(limit).all()

    def _feedback_tags_for_ui():
        all_tags = FeedbackTag.query.order_by(FeedbackTag.name.asc(), FeedbackTag.id.asc()).all()
        seen = set()
        unique = []
        for tag in all_tags:
            key = (tag.target_type, (tag.name or "").strip().lower())
            if key in seen:
                continue
            seen.add(key)
            unique.append(tag)
        return unique, all_tags

    def _ensure_study_tables():
        try:
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS study_preferences (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      user_id INT NOT NULL UNIQUE,
                      card_provider VARCHAR(20) NOT NULL DEFAULT 'site',
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS vocabulary_items (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      user_id INT NOT NULL,
                      language_id INT NULL,
                      term VARCHAR(255) NOT NULL,
                      translation VARCHAR(255) NOT NULL,
                      example_sentence TEXT,
                      source_type VARCHAR(30) NOT NULL DEFAULT 'manual',
                      source_message_id INT NULL,
                      source_prep_session_id INT NULL,
                      difficulty TINYINT DEFAULT 3,
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      UNIQUE KEY uq_vocab_user_term (user_id, term),
                      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                      FOREIGN KEY (language_id) REFERENCES languages(id) ON DELETE SET NULL,
                      FOREIGN KEY (source_message_id) REFERENCES messages(id) ON DELETE SET NULL,
                      FOREIGN KEY (source_prep_session_id) REFERENCES preparation_sessions(id) ON DELETE SET NULL
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS review_cards (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      vocabulary_item_id INT NOT NULL,
                      card_state VARCHAR(30) NOT NULL DEFAULT 'new',
                      interval_days INT DEFAULT 0,
                      ease_factor DOUBLE DEFAULT 2.5,
                      next_review_at DATETIME,
                      last_review_at DATETIME,
                      lapses_count INT DEFAULT 0,
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                      FOREIGN KEY (vocabulary_item_id) REFERENCES vocabulary_items(id) ON DELETE CASCADE
                    )
                    """
                )
            )
            db.session.execute(
                db.text(
                    """
                    CREATE TABLE IF NOT EXISTS review_attempts (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      review_card_id INT NOT NULL,
                      attempted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                      grade VARCHAR(20) NOT NULL,
                      response_ms INT NULL,
                      session_id INT NULL,
                      FOREIGN KEY (review_card_id) REFERENCES review_cards(id) ON DELETE CASCADE,
                      FOREIGN KEY (session_id) REFERENCES conversation_sessions(id) ON DELETE SET NULL
                    )
                    """
                )
            )
            db.session.commit()
            return True
        except Exception:
            db.session.rollback()
            return False

    def _current_card_provider():
        if not current_user.is_authenticated:
            return "site"
        _ensure_study_tables()
        try:
            pref = StudyPreference.query.filter_by(user_id=current_user.id).first()
            return (pref.card_provider if pref else "site") or "site"
        except Exception:
            db.session.rollback()
            return "site"

    def _schedule_next_review(card, grade):
        ef = float(card.ease_factor or 2.5)
        interval = int(card.interval_days or 0)
        if grade == "again":
            card.card_state = "relearning"
            card.lapses_count = int(card.lapses_count or 0) + 1
            interval = 1
            ef = max(1.3, ef - 0.2)
        elif grade == "hard":
            card.card_state = "learning" if interval == 0 else "review"
            interval = max(1, int(interval * 1.2) if interval > 0 else 2)
            ef = max(1.3, ef - 0.05)
        elif grade == "easy":
            card.card_state = "review"
            interval = max(3, int(interval * ef * 1.3) if interval > 0 else 4)
            ef = min(3.5, ef + 0.1)
        else:
            card.card_state = "review"
            interval = max(2, int(interval * ef) if interval > 0 else 3)
        now = datetime.utcnow()
        card.interval_days = interval
        card.ease_factor = ef
        card.last_review_at = now
        card.next_review_at = now if grade == "again" else (now + timedelta(days=interval))

    def _ensure_review_cards_for_user(user_id):
        vocab_items = VocabularyItem.query.filter_by(user_id=user_id).all()
        created = 0
        for vocab in vocab_items:
            existing = ReviewCard.query.filter_by(vocabulary_item_id=vocab.id).first()
            if existing:
                continue
            db.session.add(
                ReviewCard(
                    vocabulary_item_id=vocab.id,
                    card_state="new",
                    interval_days=0,
                    ease_factor=2.5,
                    next_review_at=datetime.utcnow(),
                )
            )
            created += 1
        if created:
            db.session.commit()

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return render_template("index.html")

    @app.route("/set-site-language/<lang_code>")
    def set_site_language(lang_code):
        normalized = (lang_code or "ru").strip().lower()
        if normalized not in TRANSLATIONS:
            normalized = "ru"
        next_url = request.args.get("next") or url_for("index")
        response = redirect(next_url)
        response.set_cookie("site_language", normalized, max_age=60 * 60 * 24 * 365, samesite="Lax")
        if current_user.is_authenticated:
            current_user.site_language = normalized
            db.session.commit()
        return response

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            email = request.form["email"].lower().strip()
            username = request.form["username"].strip()
            password = request.form["password"].strip()
            language_id = request.form.get("language_id")
            custom_language = request.form.get("custom_language")
            custom_ai_language = request.form.get("custom_ai_language")
            site_language = (request.form.get("site_language") or "ru").strip().lower()
            if site_language not in TRANSLATIONS:
                site_language = "ru"

            if not _is_valid_email(email):
                flash("Введите корректный email с доменом, например user@example.com.", "danger")
                return redirect(url_for("register"))

            if _email_exists(email):
                flash("Email уже зарегистрирован", "danger")
                return redirect(url_for("register"))
            if _username_exists(username):
                flash("Имя пользователя уже используется", "danger")
                return redirect(url_for("register"))

            user = User(
                email=email,
                username=username,
                display_name=request.form.get("display_name"),
                gender=request.form.get("gender") or None,
                ai_response_language=request.form.get("ai_response_language", "ru"),
                site_language=site_language,
            )
            if language_id:
                user.native_language_id = int(language_id)
            elif custom_language:
                language_code = custom_language.casefold().strip()
                existing_language = Language.query.filter_by(code=language_code).first()
                if existing_language:
                    user.native_language_id = existing_language.id
                else:
                    custom = Language(name=custom_language.strip(), code=language_code)
                    db.session.add(custom)
                    db.session.flush()
                    user.native_language_id = custom.id

            user.set_password(password)
            if custom_ai_language:
                user.ai_response_language = custom_ai_language.strip()

            if email == app.config["OWNER_EMAIL"]:
                user.is_owner = True

            db.session.add(user)
            db.session.commit()
            _send_verification_email(user, app)
            flash("Проверьте почту для подтверждения", "info")
            response = redirect(url_for("login"))
            response.set_cookie(
                "site_language",
                (user.site_language or "ru"),
                max_age=60 * 60 * 24 * 365,
                samesite="Lax",
            )
            return response

        languages = _get_languages_for_ui()
        return render_template("register.html", languages=languages, site_language=_get_site_language())

    def _send_verification_email(user, app):
        token = secrets.token_urlsafe(32)
        verification = EmailVerification(
            user_id=user.id,
            token=token,
            expires_at=datetime.utcnow() + timedelta(hours=24),
        )
        db.session.add(verification)
        db.session.commit()

        verify_url = url_for("verify_email", token=token, _external=True)
        if app.config["MAIL_DEBUG"]:
            flash(f"[DEBUG] Ссылка подтверждения: {verify_url}", "warning")
            return

        msg = Message("Подтверждение почты", recipients=[user.email])
        msg.body = f"Перейдите по ссылке для подтверждения: {verify_url}"
        mail.send(msg)

    @app.route("/verify/<token>")
    def verify_email(token):
        verification = EmailVerification.query.filter_by(token=token, used_at=None).first()
        if not verification or verification.expires_at < datetime.utcnow():
            flash("Ссылка недействительна или истекла", "danger")
            return redirect(url_for("login"))

        user = User.query.get(verification.user_id)
        user.is_verified = True
        verification.used_at = datetime.utcnow()
        db.session.commit()
        flash("Почта подтверждена", "success")
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            identifier = request.form["identifier"].strip()
            password = request.form["password"].strip()
            user = User.query.filter(
                (User.email == identifier) | (User.username == identifier)
            ).first()
            if not user or not user.check_password(password):
                flash("Неверные учетные данные", "danger")
                return redirect(url_for("login"))
            login_user(user)
            next_url = (request.form.get("next") or request.args.get("next") or "").strip()
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("dashboard")
            response = redirect(next_url)
            response.set_cookie(
                "site_language",
                (user.site_language or "ru"),
                max_age=60 * 60 * 24 * 365,
                samesite="Lax",
            )
            return response
        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("index"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        contacts = Contact.query.filter_by(owner_id=current_user.id).all()
        sessions = ConversationSession.query.filter(
            ConversationSession.host_id == current_user.id,
            ConversationSession.status != "deleted",
        ).all()
        dashboard_metrics = {
            "active_goals": 0,
            "goal_completion_pct": 0.0,
            "avg_feedback_score": 0.0,
            "vocabulary_size": 0,
            "overdue_cards": 0,
        }
        try:
            metrics_row = db.session.execute(
                db.text(
                    """
                    SELECT active_goals, goal_completion_pct, avg_feedback_score, vocabulary_size, overdue_cards
                    FROM vw_user_learning_dashboard
                    WHERE user_id = :user_id
                    """
                ),
                {"user_id": current_user.id},
            ).mappings().first()
            if metrics_row:
                dashboard_metrics.update({k: metrics_row[k] for k in dashboard_metrics.keys()})
        except Exception:
            db.session.rollback()
        return render_template(
            "dashboard.html",
            contacts=contacts,
            sessions=sessions,
            dashboard_metrics=dashboard_metrics,
        )

    @app.route("/users")
    @login_required
    def users_index():
        search = (request.args.get("q") or "").strip()
        gender = (request.args.get("gender") or "").strip()
        language_id = (request.args.get("language_id") or "").strip()

        query = User.query
        if search:
            pattern = f"%{search.lower()}%"
            query = query.filter(
                db.or_(
                    db.func.lower(User.username).like(pattern),
                    db.func.lower(User.display_name).like(pattern),
                )
            )
        if gender in {"male", "female"}:
            query = query.filter(User.gender == gender)
        if language_id:
            try:
                query = query.filter(User.native_language_id == int(language_id))
            except ValueError:
                language_id = ""

        users = query.order_by(User.display_name.asc(), User.username.asc()).all()
        existing_contact_user_ids = {
            contact.linked_user_id
            for contact in Contact.query.filter(
                Contact.owner_id == current_user.id,
                Contact.linked_user_id.isnot(None),
            ).all()
        }
        languages = _get_languages_for_ui()
        return render_template(
            "users.html",
            users=users,
            existing_contact_user_ids=existing_contact_user_ids,
            languages=languages,
            selected_language_id=language_id,
            selected_gender=gender,
            search=search,
        )

    @app.route("/contacts/new", methods=["GET", "POST"])
    @login_required
    def new_contact():
        if request.method == "POST":
            linked_user_id = request.form.get("linked_user_id") or None
            linked_user = None
            if linked_user_id:
                linked_user = User.query.get(int(linked_user_id))
                if not linked_user:
                    flash("Выбранный пользователь не найден", "danger")
                    return redirect(url_for("new_contact"))
                existing_link = Contact.query.filter_by(
                    owner_id=current_user.id, linked_user_id=linked_user.id
                ).first()
                if existing_link:
                    flash("Этот пользователь уже добавлен в список", "warning")
                    return redirect(url_for("dashboard"))
            if not linked_user and not request.form.get("name"):
                flash("Укажите имя собеседника", "danger")
                return redirect(url_for("new_contact"))
            if not linked_user:
                existing_manual = Contact.query.filter_by(
                    owner_id=current_user.id, name=request.form["name"]
                ).first()
                if existing_manual:
                    flash("Собеседник с таким именем уже существует", "warning")
                    return redirect(url_for("dashboard"))
            contact_language_item = (
                linked_user.native_language
                if linked_user
                else _get_or_create_language_from_form(
                    request.form.get("language_id"), request.form.get("custom_language")
                )
            )
            contact = Contact(
                owner_id=current_user.id,
                name=(linked_user.display_name or linked_user.username) if linked_user else request.form["name"],
                gender=linked_user.gender if linked_user else request.form.get("gender"),
                language_id=contact_language_item.id if contact_language_item else None,
                interests=request.form.get("interests"),
                speech_habits=request.form.get("speech_habits"),
                notes=request.form.get("notes"),
                contact_type="native" if linked_user else request.form.get("contact_type", "manual"),
                linked_user_id=linked_user.id if linked_user else None,
            )
            db.session.add(contact)
            db.session.flush()

            for field_name, field_value in zip(
                request.form.getlist("custom_field_name"),
                request.form.getlist("custom_field_value"),
            ):
                if field_name.strip():
                    db.session.add(
                        ContactField(
                            contact_id=contact.id,
                            field_name=field_name,
                            field_value=field_value,
                        )
                    )

            db.session.commit()
            flash("Контакт добавлен", "success")
            return redirect(url_for("dashboard"))
        users = User.query.filter(User.id != current_user.id).all()
        languages = _get_languages_for_ui()
        selected_linked_user_id = (request.args.get("linked_user_id") or "").strip()
        return render_template(
            "contact_new.html",
            users=users,
            languages=languages,
            selected_linked_user_id=selected_linked_user_id,
        )

    @app.route("/contacts/<int:contact_id>")
    @login_required
    def contact_detail(contact_id):
        contact = Contact.query.filter_by(id=contact_id, owner_id=current_user.id).first_or_404()
        return render_template("contact_detail.html", contact=contact)

    @app.route("/contacts/<int:contact_id>/edit", methods=["GET", "POST"])
    @login_required
    def contact_edit(contact_id):
        contact = Contact.query.filter_by(id=contact_id, owner_id=current_user.id).first_or_404()
        if request.method == "POST":
            contact.name = (request.form.get("name") or contact.name).strip()
            contact.interests = request.form.get("interests")
            contact.speech_habits = request.form.get("speech_habits")
            contact.notes = request.form.get("notes")
            contact.gender = request.form.get("gender")
            contact_language_item = _get_or_create_language_from_form(
                request.form.get("language_id"), request.form.get("custom_language")
            )
            contact.language_id = contact_language_item.id if contact_language_item else None
            if not contact.linked_user_id:
                contact.contact_type = request.form.get("contact_type", contact.contact_type)
            db.session.commit()
            flash("Данные собеседника обновлены", "success")
            return redirect(url_for("dashboard"))
        languages = _get_languages_for_ui()
        return render_template("contact_edit.html", contact=contact, languages=languages)

    @app.route("/contacts/<int:contact_id>/delete", methods=["POST"])
    @login_required
    def contact_delete(contact_id):
        contact = Contact.query.filter_by(id=contact_id, owner_id=current_user.id).first_or_404()
        db.session.delete(contact)
        db.session.commit()
        flash("Собеседник удален", "success")
        return redirect(url_for("dashboard"))

    @app.route("/preparation", methods=["GET", "POST"])
    @login_required
    def preparation():
        contacts = Contact.query.filter_by(owner_id=current_user.id).all()
        recent_versions = (
            PreparationSessionVersion.query.join(
                PreparationSession,
                PreparationSession.id == PreparationSessionVersion.preparation_session_id,
            )
            .filter(PreparationSession.user_id == current_user.id)
            .order_by(PreparationSessionVersion.created_at.desc())
            .limit(10)
            .all()
        )
        prep_session = None
        if request.method == "POST":
            prep_session = PreparationSession(
                user_id=current_user.id,
                contact_id=request.form.get("contact_id") or None,
                transcript_text=request.form.get("transcript_text"),
                corrected_text=request.form.get("corrected_text"),
            )
            db.session.add(prep_session)
            db.session.flush()
            _create_prep_version(prep_session, source="manual")
            db.session.commit()
            flash("Сессия подготовки сохранена", "success")
        return render_template(
            "preparation.html",
            contacts=contacts,
            prep_session=prep_session,
            recent_versions=recent_versions,
        )

    @app.route("/preparation/sessions")
    @login_required
    def preparation_sessions():
        sessions_list = PreparationSession.query.filter_by(user_id=current_user.id).order_by(
            PreparationSession.created_at.desc()
        ).all()
        return render_template("preparation_sessions.html", sessions=sessions_list)

    @app.route(
        "/preparation/sessions/<int:session_id>/delete",
        methods=["POST"],
        endpoint="preparation_session_remove",
    )
    @login_required
    def remove_preparation_session(session_id):
        session_item = PreparationSession.query.filter_by(
            id=session_id, user_id=current_user.id
        ).first_or_404()
        db.session.delete(session_item)
        db.session.commit()
        flash("Задача удалена.", "success")
        return redirect(url_for("goals"))

    @login_required
    def learning_home():
        prep_sessions = PreparationSession.query.filter_by(user_id=current_user.id).order_by(
            PreparationSession.created_at.desc()
        ).all()
        contacts = Contact.query.filter_by(owner_id=current_user.id).all()
        contact_language_map = {}
        for contact in contacts:
            language_item = _contact_language(contact)
            if language_item:
                contact_language_map[str(contact.id)] = _language_display_name(language_item)
        fragments = _top_learning_fragments(current_user.id, limit=20)
        vocabulary_topics = VocabularyTopic.query.filter_by(user_id=current_user.id).order_by(VocabularyTopic.name.asc()).all()
        return render_template(
            "study.html",
            prep_sessions=prep_sessions,
            contacts=contacts,
            contact_language_map=contact_language_map,
            fragments=fragments,
            vocabulary_topics=vocabulary_topics,
            external_debug=_external_debug_enabled(),
        )
        completion = TaskCompletion(
            task_id=task.id,
            user_id=current_user.id,
            evidence_type=(request.form.get("evidence_type") or "manual").strip(),
            notes=(request.form.get("notes") or "").strip() or None,
        )
        task.status = "done"
        db.session.add(completion)
        metric_date = datetime.utcnow().date()
        metric = GoalMetric.query.filter_by(
            goal_id=task.goal_id,
            metric_date=metric_date,
            metric_name="tasks_completed",
        ).first()
        if not metric:
            metric = GoalMetric(
                goal_id=task.goal_id,
                metric_date=metric_date,
                metric_name="tasks_completed",
                metric_value=0,
            )
            db.session.add(metric)
        metric.metric_value = float(metric.metric_value or 0) + 1.0
        db.session.commit()
        flash("Задача отмечена как выполненная.", "success")
        return redirect(url_for("goals"))

    @login_required
    def learning_reviews_page():
        payload = _build_review_payload(current_user.id)
        return render_template("study_reviews.html", current_card=payload["current_card"], stats=payload["stats"])

    def _build_review_payload(user_id):
        _ensure_study_tables()
        _ensure_review_cards_for_user(user_id)
        now = datetime.utcnow()
        def _is_due(dt_value):
            if dt_value is None:
                return True
            return dt_value.date() <= now.date()
        cards = (
            ReviewCard.query.join(VocabularyItem, VocabularyItem.id == ReviewCard.vocabulary_item_id)
            .filter(VocabularyItem.user_id == user_id)
            .order_by(ReviewCard.next_review_at.isnot(None), ReviewCard.next_review_at.asc())
            .limit(200)
            .all()
        )
        due_cards = [card for card in cards if _is_due(card.next_review_at)]
        current_card = due_cards[0] if due_cards else None
        stats = {
            "due": len(due_cards),
            "new": len([card for card in cards if (card.card_state or "new") == "new"]),
            "review": len([card for card in cards if (card.card_state or "") == "review"]),
            "learning": len([card for card in cards if (card.card_state or "") in {"learning", "relearning"}]),
        }
        serialized_card = None
        if current_card:
            serialized_card = {
                "id": current_card.id,
                "term": current_card.vocabulary_item.term,
                "translation": current_card.vocabulary_item.translation,
            }
        return {"current_card": serialized_card, "stats": stats}

    @login_required
    def learning_cards_page():
        query_text = (request.args.get("q") or "").strip()
        query = VocabularyItem.query.filter_by(user_id=current_user.id)
        if query_text:
            like = f"%{query_text}%"
            query = query.filter(
                (VocabularyItem.term.ilike(like)) | (VocabularyItem.translation.ilike(like))
            )
        cards = query.order_by(VocabularyItem.updated_at.desc()).limit(300).all()
        if cards:
            ids = [item.id for item in cards]
            review_items = ReviewCard.query.filter(ReviewCard.vocabulary_item_id.in_(ids)).all()
            state_map = {item.vocabulary_item_id: (item.card_state or "new") for item in review_items}
            for item in cards:
                item.review_state = state_map.get(item.id, "new")
        return render_template("study_cards.html", cards=cards, q=query_text)

    @login_required
    def learning_review_grade_page(card_id):
        card = (
            ReviewCard.query.join(VocabularyItem, VocabularyItem.id == ReviewCard.vocabulary_item_id)
            .filter(ReviewCard.id == card_id, VocabularyItem.user_id == current_user.id)
            .first_or_404()
        )
        grade = (request.form.get("grade") or "good").strip()
        if grade not in {"again", "good", "easy"}:
            grade = "good"
        _apply_review_grade(card, grade)
        flash("Результат повторения сохранен.", "success")
        return redirect(url_for("learning_reviews_page"))

    app.add_url_rule("/study", endpoint="learning_home", view_func=learning_home)
    app.add_url_rule("/study/reviews", endpoint="learning_reviews_page", view_func=learning_reviews_page)
    app.add_url_rule("/study/cards", endpoint="learning_cards_page", view_func=learning_cards_page)
    app.add_url_rule(
        "/study/reviews/<int:card_id>/grade",
        endpoint="learning_review_grade_page",
        view_func=learning_review_grade_page,
        methods=["POST"],
    )

    def _apply_review_grade(card, grade):
        procedure_applied = False
        try:
            db.session.execute(
                db.text("CALL sp_schedule_next_review(:card_id, :grade)"),
                {"card_id": card.id, "grade": grade},
            )
            procedure_applied = True
            db.session.refresh(card)
        except Exception:
            db.session.rollback()
            card = (
                ReviewCard.query.join(VocabularyItem, VocabularyItem.id == ReviewCard.vocabulary_item_id)
                .filter(ReviewCard.id == card.id, VocabularyItem.user_id == current_user.id)
                .first_or_404()
            )
        if not procedure_applied:
            _schedule_next_review(card, grade)
        if grade == "again":
            card.card_state = "relearning"
            card.next_review_at = datetime.utcnow()
        db.session.add(ReviewAttempt(review_card_id=card.id, grade=grade))
        db.session.commit()

    @app.route("/api/study/reviews/grade", methods=["POST"])
    @login_required
    def api_study_reviews_grade():
        payload = request.get_json(silent=True) or {}
        card_id = int(payload.get("card_id", 0) or 0)
        grade = (payload.get("grade") or "good").strip()
        if grade not in {"again", "good", "easy"}:
            grade = "good"
        card = (
            ReviewCard.query.join(VocabularyItem, VocabularyItem.id == ReviewCard.vocabulary_item_id)
            .filter(ReviewCard.id == card_id, VocabularyItem.user_id == current_user.id)
            .first_or_404()
        )
        _apply_review_grade(card, grade)
        payload = _build_review_payload(current_user.id)
        if grade == "again":
            payload["current_card"] = {
                "id": card.id,
                "term": card.vocabulary_item.term,
                "translation": card.vocabulary_item.translation,
            }
            payload["stats"]["due"] = max(1, int(payload["stats"].get("due", 0)))
        return jsonify({"ok": True, **payload})

    @app.route("/goals")
    @login_required
    def goals():
        goals_list = LearningGoal.query.filter_by(user_id=current_user.id).order_by(LearningGoal.created_at.desc()).all()
        tasks_by_goal = {}
        metrics_by_goal = {}
        for goal in goals_list:
            tasks_by_goal[goal.id] = GoalTask.query.filter_by(goal_id=goal.id).order_by(
                GoalTask.status.asc(), GoalTask.priority.asc(), GoalTask.created_at.desc()
            ).all()
            metrics_by_goal[goal.id] = GoalMetric.query.filter_by(goal_id=goal.id).order_by(
                GoalMetric.metric_date.desc()
            ).limit(7).all()
        return render_template("goals.html", goals=goals_list, tasks_by_goal=tasks_by_goal, metrics_by_goal=metrics_by_goal)

    @app.route("/goals/new", methods=["POST"])
    @login_required
    def goals_new():
        title = (request.form.get("title") or "").strip()
        if not title:
            flash("Укажите название цели.", "danger")
            return redirect(url_for("goals"))
        goal = LearningGoal(
            user_id=current_user.id,
            title=title,
            goal_type=(request.form.get("goal_type") or "custom").strip(),
            target_value=int(request.form.get("target_value")) if (request.form.get("target_value") or "").isdigit() else None,
            status="active",
        )
        deadline_raw = (request.form.get("deadline_at") or "").strip()
        if deadline_raw:
            try:
                goal.deadline_at = datetime.strptime(deadline_raw, "%Y-%m-%dT%H:%M")
            except ValueError:
                pass
        db.session.add(goal)
        db.session.commit()
        flash("Цель добавлена.", "success")
        return redirect(url_for("goals"))

    @app.route("/goals/<int:goal_id>/tasks/new", methods=["POST"])
    @login_required
    def goals_task_new(goal_id):
        goal = LearningGoal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
        title = (request.form.get("title") or "").strip()
        if not title:
            flash("Название задачи не может быть пустым.", "danger")
            return redirect(url_for("goals"))
        task = GoalTask(
            goal_id=goal.id,
            title=title,
            description=(request.form.get("description") or "").strip() or None,
            priority=int(request.form.get("priority")) if (request.form.get("priority") or "").isdigit() else 2,
            status="todo",
        )
        due_raw = (request.form.get("due_at") or "").strip()
        if due_raw:
            try:
                task.due_at = datetime.strptime(due_raw, "%Y-%m-%dT%H:%M")
            except ValueError:
                pass
        db.session.add(task)
        db.session.commit()
        flash("Задача добавлена.", "success")
        return redirect(url_for("goals"))

    @app.route("/goals/<int:goal_id>/edit", methods=["POST"])
    @login_required
    def goals_edit(goal_id):
        goal = LearningGoal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
        title = (request.form.get("title") or "").strip()
        if not title:
            flash("Название цели не может быть пустым.", "danger")
            return redirect(url_for("goals"))
        goal.title = title
        goal.goal_type = (request.form.get("goal_type") or goal.goal_type or "custom").strip()
        goal.target_value = int(request.form.get("target_value")) if (request.form.get("target_value") or "").isdigit() else None
        deadline_raw = (request.form.get("deadline_at") or "").strip()
        goal.deadline_at = None
        if deadline_raw:
            try:
                goal.deadline_at = datetime.strptime(deadline_raw, "%Y-%m-%dT%H:%M")
            except ValueError:
                pass
        db.session.commit()
        flash("Цель обновлена.", "success")
        return redirect(url_for("goals"))

    @app.route("/goals/<int:goal_id>/delete", methods=["POST"])
    @login_required
    def goals_delete(goal_id):
        goal = LearningGoal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
        db.session.delete(goal)
        db.session.commit()
        flash("Цель удалена.", "success")
        return redirect(url_for("goals"))

    @app.route("/goals/tasks/<int:task_id>/edit", methods=["POST"])
    @login_required
    def goals_task_edit(task_id):
        task = (
            GoalTask.query.join(LearningGoal, LearningGoal.id == GoalTask.goal_id)
            .filter(GoalTask.id == task_id, LearningGoal.user_id == current_user.id)
            .first_or_404()
        )
        title = (request.form.get("title") or "").strip()
        if not title:
            flash("Название задачи не может быть пустым.", "danger")
            return redirect(url_for("goals"))
        task.title = title
        task.description = (request.form.get("description") or "").strip() or None
        task.priority = int(request.form.get("priority")) if (request.form.get("priority") or "").isdigit() else task.priority
        due_raw = (request.form.get("due_at") or "").strip()
        task.due_at = None
        if due_raw:
            try:
                task.due_at = datetime.strptime(due_raw, "%Y-%m-%dT%H:%M")
            except ValueError:
                pass
        db.session.commit()
        flash("Задача обновлена.", "success")
        return redirect(url_for("goals"))

    @app.route("/goals/tasks/<int:task_id>/delete", methods=["POST"])
    @login_required
    def goals_task_delete(task_id):
        task = (
            GoalTask.query.join(LearningGoal, LearningGoal.id == GoalTask.goal_id)
            .filter(GoalTask.id == task_id, LearningGoal.user_id == current_user.id)
            .first_or_404()
        )
        db.session.delete(task)
        db.session.commit()
        flash("Задача удалена.", "success")
        return redirect(url_for("goals"))

    @app.route("/goals/tasks/<int:task_id>/complete", methods=["POST"])
    @login_required
    def goals_task_complete(task_id):
        task = (
            GoalTask.query.join(LearningGoal, LearningGoal.id == GoalTask.goal_id)
            .filter(GoalTask.id == task_id, LearningGoal.user_id == current_user.id)
            .first_or_404()
        )
        completion = TaskCompletion(
            task_id=task.id,
            user_id=current_user.id,
            evidence_type=(request.form.get("evidence_type") or "manual").strip(),
            notes=(request.form.get("notes") or "").strip() or None,
        )
        task.status = "done"
        db.session.add(completion)
        metric_date = datetime.utcnow().date()
        metric = GoalMetric.query.filter_by(
            goal_id=task.goal_id,
            metric_date=metric_date,
            metric_name="tasks_completed",
        ).first()
        if not metric:
            metric = GoalMetric(
                goal_id=task.goal_id,
                metric_date=metric_date,
                metric_name="tasks_completed",
                metric_value=0,
            )
            db.session.add(metric)
        metric.metric_value = float(metric.metric_value or 0) + 1.0
        db.session.commit()
        flash("Задача отмечена как выполненная.", "success")
        return redirect(url_for("goals"))

    @app.route("/sessions")
    @login_required
    def sessions():
        sessions_list = ConversationSession.query.filter(
            ConversationSession.host_id == current_user.id,
            ConversationSession.status != "deleted",
        ).all()
        participating_sessions = ConversationSession.query.filter(
            ConversationSession.host_id != current_user.id,
            ConversationSession.status != "deleted",
            _session_access_filter_for_user(current_user),
        ).all()
        visible_sessions = sessions_list + participating_sessions
        participants_count = {
            item.id: len(_active_participants(item.access_code))
            for item in visible_sessions
        }
        feedback_by_session = {
            item.conversation_session_id: item
            for item in SessionFeedback.query.filter(
                SessionFeedback.from_user_id == current_user.id,
                SessionFeedback.conversation_session_id.in_([s.id for s in visible_sessions] or [-1]),
            ).all()
        }
        feedback_tags, all_feedback_tags = _feedback_tags_for_ui()
        feedback_entries = (
            SessionFeedback.query.filter_by(from_user_id=current_user.id)
            .order_by(SessionFeedback.updated_at.desc())
            .limit(12)
            .all()
        )
        tag_by_id = {tag.id: tag for tag in all_feedback_tags}
        registered_users = _selectable_session_users()
        related_user_ids = {session.host_id for session in visible_sessions}
        related_user_ids.update(session.guest_user_id for session in visible_sessions if session.guest_user_id)
        registered_user_by_id = {
            user.id: user
            for user in User.query.filter(User.id.in_(related_user_ids)).all()
        } if related_user_ids else {}
        return render_template(
            "sessions.html",
            sessions=sessions_list,
            participating_sessions=participating_sessions,
            registered_users=registered_users,
            registered_user_by_id=registered_user_by_id,
            participants_count=participants_count,
            feedback_by_session=feedback_by_session,
            feedback_tags=feedback_tags,
            feedback_entries=feedback_entries,
            tag_by_id=tag_by_id,
            external_debug=_external_debug_enabled(),
        )

    @app.route("/sessions/new", methods=["POST"])
    @login_required
    def sessions_new():
        invitee_type = (request.form.get("invitee_type") or "guest").strip()
        guest_email = (request.form.get("guest_email") or "").strip().lower()
        guest_user = None
        if invitee_type == "registered":
            try:
                guest_user_id = int(request.form.get("guest_user_id") or 0)
            except ValueError:
                guest_user_id = 0
            selectable_user_ids = {user.id for user in _selectable_session_users()}
            if guest_user_id not in selectable_user_ids:
                flash("Выберите пользователя сайта из списка перед созданием ссылки.", "danger")
                return redirect(url_for("sessions"))
            guest_user = db.session.get(User, guest_user_id)
            guest_email = (guest_user.email or "").strip().lower()
        elif not guest_email or "@" not in guest_email:
            flash("Введите корректный email гостя перед созданием ссылки.", "danger")
            return redirect(url_for("sessions"))
        starts_at = datetime.utcnow()
        access_code = secrets.token_hex(4)
        session_item = ConversationSession(
            host_id=current_user.id,
            guest_email=guest_email,
            guest_user_id=guest_user.id if guest_user else None,
            access_code=access_code,
            status="inactive",
            starts_at=starts_at,
        )
        db.session.add(session_item)
        db.session.commit()
        flash("Сессия создана", "success")
        return redirect(url_for("sessions"))

    @app.route("/sessions/<int:session_id>/delete", methods=["POST"])
    @login_required
    def sessions_delete(session_id):
        session_item = ConversationSession.query.filter_by(
            id=session_id,
            host_id=current_user.id,
        ).first_or_404()
        feedback_count = SessionFeedback.query.filter_by(conversation_session_id=session_item.id).count()
        avg_score = db.session.query(
            (
                (SessionFeedback.fluency_score + SessionFeedback.clarity_score + SessionFeedback.grammar_score) / 3.0
            )
        ).filter(
            SessionFeedback.conversation_session_id == session_item.id
        ).scalar()
        db.session.add(
            InteractionLog(
                user_id=current_user.id,
                action="session_deleted",
                payload={
                    "session_id": session_item.id,
                    "access_code": session_item.access_code,
                    "feedback_count": feedback_count,
                    "feedback_avg_score": round(float(avg_score), 2) if avg_score is not None else None,
                },
            )
        )
        ACTIVE_ROOM_PARTICIPANTS.pop(session_item.access_code, None)
        ROOM_SIGNAL_EVENTS.pop(session_item.access_code, None)
        ROOM_CHAT_MESSAGES.pop(session_item.access_code, None)
        ROOM_CHAT_SEQ.pop(session_item.access_code, None)
        ROOM_CALL_STATES.pop(session_item.access_code, None)
        session_item.status = "deleted"
        db.session.commit()
        flash("Сессия удалена", "success")
        return redirect(url_for("sessions"))

    @app.route("/sessions/<int:session_id>/feedback", methods=["POST"])
    @login_required
    def sessions_feedback_save(session_id):
        session_item = ConversationSession.query.filter(
            ConversationSession.id == session_id,
            ConversationSession.status != "deleted",
            _session_access_filter_for_user(current_user),
        ).first_or_404()
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "forbidden"}), 403
        invited_user = db.session.get(User, session_item.guest_user_id) if session_item.guest_user_id else None
        if identity["is_host"]:
            to_user_id = invited_user.id if invited_user else None
            to_email = (session_item.guest_email or "").strip().lower() or None
        else:
            to_user_id = session_item.host_id
            host_user = db.session.get(User, session_item.host_id)
            to_email = (host_user.email or "").strip().lower() if host_user else None
        try:
            fluency = int(request.form.get("fluency_score", "0"))
            clarity = int(request.form.get("clarity_score", "0"))
            grammar = int(request.form.get("grammar_score", "0"))
        except ValueError:
            flash("Оценки должны быть числами от 1 до 10.", "danger")
            return redirect(request.referrer or url_for("sessions"))

        if min(fluency, clarity, grammar) < 1 or max(fluency, clarity, grammar) > 10:
            flash("Оценки должны быть в диапазоне от 1 до 10.", "danger")
            return redirect(request.referrer or url_for("sessions"))

        comment = (request.form.get("comment") or "").strip() or None
        selected_tag_ids = []
        for raw_id in request.form.getlist("tag_ids"):
            if raw_id.isdigit():
                selected_tag_ids.append(int(raw_id))
        available_tags = {
            tag.id: tag
            for tag in FeedbackTag.query.filter(FeedbackTag.id.in_(selected_tag_ids or [-1])).all()
        }
        feedback = SessionFeedback.query.filter_by(
            conversation_session_id=session_item.id,
            from_user_id=current_user.id,
        ).first()
        if not feedback:
            feedback = SessionFeedback(
                conversation_session_id=session_item.id,
                from_user_id=current_user.id,
            )
            db.session.add(feedback)

        feedback.to_user_id = to_user_id
        feedback.to_email = to_email
        feedback.fluency_score = fluency
        feedback.clarity_score = clarity
        feedback.grammar_score = grammar
        feedback.comment = comment
        db.session.flush()

        SessionFeedbackTagMap.query.filter_by(feedback_id=feedback.id).delete()
        for tag_id in selected_tag_ids:
            if tag_id in available_tags:
                db.session.add(SessionFeedbackTagMap(feedback_id=feedback.id, tag_id=tag_id, weight=1))

        db.session.add(
            InteractionLog(
                user_id=current_user.id,
                action="session_feedback_saved",
                payload={
                    "session_id": session_item.id,
                    "feedback_id": feedback.id,
                    "scores": {"fluency": fluency, "clarity": clarity, "grammar": grammar},
                    "tags": [available_tags[tag_id].code for tag_id in selected_tag_ids if tag_id in available_tags],
                },
            )
        )
        db.session.commit()
        flash("Оценка сессии сохранена.", "success")
        return redirect(request.referrer or url_for("sessions"))

    @app.route("/sessions/room/<access_code>/call-state", methods=["GET", "POST"])
    def sessions_room_call_state(access_code):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403
        participants = _active_participants(access_code)
        current_status = _sync_session_activity_status(access_code, participants)
        if request.method == "GET":
            return jsonify(
                {
                    "ok": True,
                    "call_active": bool(ROOM_CALL_STATES.get(access_code, {}).get("active")),
                    "status": current_status,
                    "participants_count": len(participants),
                }
            )
        payload = request.get_json(silent=True) or {}
        call_active = bool(payload.get("call_active"))
        ROOM_CALL_STATES[access_code] = {
            "active": call_active,
            "updated_at": datetime.utcnow(),
            "actor": identity.get("email"),
        }
        db.session.add(
            InteractionLog(
                user_id=current_user.id if current_user.is_authenticated else None,
                action="session_call_state_changed",
                payload={
                    "session_id": session_item.id,
                    "call_active": call_active,
                    "room_status": current_status,
                    "access_code": access_code,
                    "actor": identity.get("email"),
                },
            )
        )
        db.session.commit()
        return jsonify(
            {
                "ok": True,
                "call_active": call_active,
                "status": current_status,
                "participants_count": len(participants),
            }
        )

    @app.route("/sessions/<int:session_id>/participants")
    @login_required
    def sessions_participants(session_id):
        session_item = ConversationSession.query.filter(
            ConversationSession.id == session_id,
            ConversationSession.status != "deleted",
            _session_access_filter_for_user(current_user),
        ).first_or_404()
        if not _can_access_session_item(session_item):
            return jsonify({"error": "forbidden"}), 403
        participants = _active_participants(session_item.access_code)
        return jsonify(
            {
                "count": len(participants),
                "participants": [payload["email"] for payload in participants.values()],
            }
        )

    @app.route("/sessions/room/<access_code>", methods=["GET", "POST"])
    def sessions_room(access_code):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return render_template("session_room_gate.html", session_item=session_item, room_deleted=True), 410
        allowed_guest_email = (session_item.guest_email or "").strip().lower()
        identity = _resolve_room_identity(session_item)
        if not identity:
            if getattr(session_item, "guest_user_id", None):
                return (
                    render_template(
                        "session_room_gate.html",
                        session_item=session_item,
                        registered_required=True,
                        denied=current_user.is_authenticated,
                    ),
                    403,
                )
            session_key = f"room_guest_email:{access_code}"
            if request.method == "POST":
                submitted_email = (request.form.get("guest_email") or "").strip().lower()
                if submitted_email == allowed_guest_email:
                    flask_session[session_key] = submitted_email
                    identity = _resolve_room_identity(session_item)
                else:
                    flash("Email не совпадает с email приглашенного пользователя.", "danger")
            if not identity:
                return (
                    render_template(
                        "session_room_gate.html",
                        session_item=session_item,
                    ),
                    200,
                )

        if not _upsert_participant(access_code, identity["email"]):
            return render_template("session_room_gate.html", session_item=session_item, room_busy=True), 403

        room_link = url_for("sessions_room", access_code=access_code, _external=True)
        qr_link = f"https://quickchart.io/qr?text={quote_plus(room_link)}&size=280"
        default_translate_code = _default_user_translation_code()
        feedback_tags = _feedback_tags_for_ui()[0] if identity["is_host"] else []
        existing_feedback = None
        existing_feedback_tag_ids = []
        if identity["is_host"] and current_user.is_authenticated:
            existing_feedback = SessionFeedback.query.filter_by(
                conversation_session_id=session_item.id,
                from_user_id=current_user.id,
            ).first()
            if existing_feedback:
                existing_feedback_tag_ids = [item.tag_id for item in existing_feedback.tags]
        return render_template(
            "session_room.html",
            session_item=session_item,
            is_host=identity["is_host"],
            participant_email=identity["email"],
            participant_name=identity["name"],
            participant_role=identity["role"],
            guest_email=allowed_guest_email,
            room_link=room_link,
            qr_link=qr_link,
            feedback_tags=feedback_tags,
            existing_feedback=existing_feedback,
            existing_feedback_tag_ids=existing_feedback_tag_ids,
            external_debug=_external_debug_enabled(),
            default_translate_name=LANGUAGES.get(default_translate_code, default_translate_code),
        )

    @app.route("/sessions/room/<access_code>/heartbeat", methods=["POST"])
    def sessions_room_heartbeat(access_code):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403
        if not _upsert_participant(access_code, identity["email"]):
            return jsonify({"error": "room_busy"}), 403
        participants = _active_participants(access_code)
        status = _sync_session_activity_status(access_code, participants)
        return jsonify(
            {
                "count": len(participants),
                "participants": [p["email"] for p in participants.values()],
                "status": status,
                "call_active": bool(ROOM_CALL_STATES.get(access_code, {}).get("active")),
            }
        )

    @app.route("/sessions/room/<access_code>/chat", methods=["GET", "POST"])
    def sessions_room_chat(access_code):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403

        if request.method == "POST":
            payload = request.get_json(silent=True) or {}
            text = (payload.get("text") or "").strip()
            if not text:
                return jsonify({"error": "empty_message"}), 400
            next_id = ROOM_CHAT_SEQ.get(access_code, 0) + 1
            ROOM_CHAT_SEQ[access_code] = next_id
            message = {
                "id": next_id,
                "sender_role": identity["role"],
                "sender_email": identity["email"],
                "text": text[:1000],
                "created_at": datetime.utcnow().isoformat(),
                "edited": False,
                "saved_to_session": None,
                "reactions": {},
            }
            ROOM_CHAT_MESSAGES.setdefault(access_code, []).append(message)
            ROOM_CHAT_MESSAGES[access_code] = ROOM_CHAT_MESSAGES[access_code][-100:]
            return jsonify({"ok": True})

        messages = ROOM_CHAT_MESSAGES.get(access_code, [])
        if messages:
            try:
                rows = db.session.execute(
                    db.text(
                        """
                        SELECT room_message_id, participant_email, emoji
                        FROM room_message_reactions
                        WHERE access_code = :access_code
                        """
                    ),
                    {"access_code": access_code},
                ).mappings()
                reaction_map = {}
                for row in rows:
                    reaction_map.setdefault(int(row["room_message_id"]), {}).setdefault(row["emoji"], set()).add(
                        str(row["participant_email"]).strip().lower()
                    )
                for msg in messages:
                    if int(msg.get("id", 0)) in reaction_map:
                        msg["reactions"] = {
                            emoji: sorted(emails) for emoji, emails in reaction_map[int(msg.get("id", 0))].items()
                        }
            except Exception:
                db.session.rollback()
        result = []
        for msg in messages:
            item = dict(msg)
            payload = _get_user_translation_payload(access_code, msg.get("id"))
            if payload:
                item["user_translation"] = {
                    "translated_text": payload.get("translated_text"),
                    "target_code": payload.get("target_code"),
                    "target_name": LANGUAGES.get(payload.get("target_code", ""), payload.get("target_code", "")),
                }
            item["reaction_summary"] = _room_reaction_summary(item, identity["email"].strip().lower())
            result.append(item)
        return jsonify({"messages": result})

    def _get_room_message(access_code, message_id):
        messages = ROOM_CHAT_MESSAGES.get(access_code, [])
        for message in messages:
            if int(message.get("id", 0)) == int(message_id):
                return message
        return None

    def _room_reaction_summary(message, viewer_email):
        reactions = message.setdefault("reactions", {})
        summary = []
        for emoji, emails in reactions.items():
            normalized_emails = sorted({str(email).strip().lower() for email in emails if str(email).strip()})
            if not normalized_emails:
                continue
            summary.append(
                {
                    "emoji": emoji,
                    "count": len(normalized_emails),
                    "mine": viewer_email in normalized_emails,
                }
            )
        return sorted(summary, key=lambda item: item["emoji"])

    @app.route("/sessions/room/<access_code>/chat/<int:message_id>/react", methods=["POST"])
    def sessions_room_chat_react(access_code, message_id):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403
        message = _get_room_message(access_code, message_id)
        if not message:
            return jsonify({"error": "not_found"}), 404
        payload = request.get_json(silent=True) or {}
        emoji = (payload.get("emoji") or "").strip()
        allowed_reactions = {"👍", "❤️", "😂", "😮", "👏", "🔥"}
        if emoji not in allowed_reactions:
            return jsonify({"error": "unsupported_reaction"}), 400
        viewer_email = identity["email"].strip().lower()
        reactions = message.setdefault("reactions", {})
        current = {str(email).strip().lower() for email in reactions.get(emoji, []) if str(email).strip()}
        if viewer_email in current:
            current.remove(viewer_email)
            try:
                db.session.execute(
                    db.text(
                        """
                        DELETE FROM room_message_reactions
                        WHERE access_code = :access_code
                          AND room_message_id = :message_id
                          AND participant_email = :email
                          AND emoji = :emoji
                        """
                    ),
                    {
                        "access_code": access_code,
                        "message_id": message_id,
                        "email": viewer_email,
                        "emoji": emoji,
                    },
                )
                db.session.commit()
            except Exception:
                db.session.rollback()
        else:
            current.add(viewer_email)
            try:
                db.session.execute(
                    db.text(
                        """
                        INSERT INTO room_message_reactions(access_code, room_message_id, participant_email, emoji)
                        VALUES (:access_code, :message_id, :email, :emoji)
                        ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP
                        """
                    ),
                    {
                        "access_code": access_code,
                        "message_id": message_id,
                        "email": viewer_email,
                        "emoji": emoji,
                    },
                )
                db.session.commit()
            except Exception:
                db.session.rollback()
        if current:
            reactions[emoji] = sorted(current)
        else:
            reactions.pop(emoji, None)
        return jsonify({"ok": True, "reactions": _room_reaction_summary(message, viewer_email)})

    @app.route("/sessions/room/<access_code>/chat/<int:message_id>/edit", methods=["POST"])
    def sessions_room_chat_edit(access_code, message_id):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403
        message = _get_room_message(access_code, message_id)
        if not message:
            return jsonify({"error": "not_found"}), 404
        if message.get("sender_email") != identity["email"]:
            return jsonify({"error": "forbidden"}), 403
        payload = request.get_json(silent=True) or {}
        new_text = (payload.get("text") or "").strip()
        if not new_text:
            return jsonify({"error": "empty_message"}), 400
        message["text"] = new_text[:1000]
        message["edited"] = True
        return jsonify({"ok": True})

    @app.route("/sessions/room/<access_code>/chat/<int:message_id>/delete", methods=["POST"])
    def sessions_room_chat_delete(access_code, message_id):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403
        message = _get_room_message(access_code, message_id)
        if not message:
            return jsonify({"error": "not_found"}), 404
        if message.get("sender_email") != identity["email"]:
            return jsonify({"error": "forbidden"}), 403
        ROOM_CHAT_MESSAGES[access_code] = [
            item for item in ROOM_CHAT_MESSAGES.get(access_code, []) if int(item.get("id", 0)) != message_id
        ]
        try:
            db.session.execute(
                db.text(
                    "DELETE FROM room_message_reactions WHERE access_code = :access_code AND room_message_id = :message_id"
                ),
                {"access_code": access_code, "message_id": message_id},
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
        return jsonify({"ok": True})

    @app.route("/sessions/room/<access_code>/chat/<int:message_id>/save", methods=["POST"])
    def sessions_room_chat_save(access_code, message_id):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403
        if not current_user.is_authenticated:
            return jsonify({"error": "auth_required"}), 403
        message = _get_room_message(access_code, message_id)
        if not message:
            return jsonify({"error": "not_found"}), 404

        target = None
        for prep in PreparationSession.query.filter_by(user_id=current_user.id).all():
            meta = prep.corrections_json or {}
            if (
                isinstance(meta, dict)
                and meta.get("source") == "conversation_room"
                and meta.get("access_code") == access_code
            ):
                target = prep
                break
        if not target:
            target = PreparationSession(
                user_id=current_user.id,
                transcript_text="",
                corrected_text="",
                corrections_json={"source": "conversation_room", "access_code": access_code},
            )
            db.session.add(target)
            db.session.flush()
        existing_text = (target.transcript_text or "").strip()
        append_text = message.get("text", "").strip()
        save_mode = (request.get_json(silent=True) or {}).get("mode", "auto")
        translation = _get_user_translation_payload(access_code, message_id)
        translated_text = (translation or {}).get("translated_text", "")
        original_text = append_text
        if save_mode == "translated" or (save_mode == "auto" and translated_text):
            append_text = translated_text or original_text
        elif save_mode == "bilingual":
            append_text = f"{original_text} - {translated_text}".strip(" -")
        target.transcript_text = f"{existing_text}\n\n{append_text}".strip() if existing_text else append_text
        message["saved_to_session"] = access_code
        _create_prep_version(target, source="chat_save")
        db.session.commit()
        return jsonify({"ok": True, "prep_session_id": target.id})

    @app.route("/sessions/room/<access_code>/chat/languages", methods=["GET"])
    def sessions_room_chat_languages(access_code):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403
        languages = [{"code": code, "name": name.title()} for code, name in LANGUAGES.items()]
        languages.sort(key=lambda item: item["name"])
        return jsonify({"languages": languages})

    @app.route("/sessions/room/<access_code>/chat/<int:message_id>/translate", methods=["POST"])
    def sessions_room_chat_translate(access_code, message_id):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403
        if not current_user.is_authenticated:
            return jsonify({"error": "auth_required"}), 403
        message = _get_room_message(access_code, message_id)
        if not message:
            return jsonify({"error": "not_found"}), 404
        payload = request.get_json(silent=True) or {}
        mode = payload.get("mode", "default")
        if mode == "default":
            target_code = _default_user_translation_code()
        else:
            target_code = _normalize_language_code(payload.get("target_code"))
        if not target_code or target_code not in LANGUAGES:
            return jsonify({"error": "unsupported_language"}), 400

        try:
            translated = TRANSLATOR.translate(message.get("text", ""), dest=target_code)
            translated_text = (translated.text or "").strip()
        except Exception as exc:
            if app.config.get("EXTERNAL_DEBUG") or app.debug:
                app.logger.exception("Translation failed: %s", exc)
            return jsonify({"error": "translation_failed"}), 502
        log_payload = {
            "access_code": access_code,
            "message_id": message_id,
            "target_code": target_code,
            "translated_text": translated_text,
            "original_text": message.get("text", ""),
        }
        db.session.add(
            InteractionLog(
                user_id=current_user.id,
                action="chat_translation",
                payload=log_payload,
            )
        )
        db.session.commit()
        if app.config.get("EXTERNAL_DEBUG") or app.debug:
            app.logger.info(
                "Translation done by user_id=%s room=%s message_id=%s lang=%s",
                current_user.id,
                access_code,
                message_id,
                target_code,
            )
        return jsonify(
            {
                "ok": True,
                "target_code": target_code,
                "target_name": LANGUAGES.get(target_code, target_code),
                "translated_text": translated_text,
            }
        )

    @app.route("/sessions/room/<access_code>/signal", methods=["GET", "POST"])
    def sessions_room_signal(access_code):
        session_item = ConversationSession.query.filter_by(
            access_code=access_code
        ).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403

        if request.method == "POST":
            payload = request.get_json(silent=True) or {}
            signal_type = payload.get("type")
            data = payload.get("data")
            if signal_type not in {"offer", "answer", "candidate", "hangup", "ready"}:
                return jsonify({"error": "unsupported_signal"}), 400
            if signal_type == "offer":
                call_id = payload.get("call_id")
                ROOM_SIGNAL_EVENTS[access_code] = [
                    event
                    for event in ROOM_SIGNAL_EVENTS.get(access_code, [])
                    if call_id and event.get("call_id") == call_id and event.get("type") == "candidate"
                ]
            events = ROOM_SIGNAL_EVENTS.setdefault(access_code, [])
            events.append(
                {
                    "sender_key": _participant_key(),
                    "sender_role": identity["role"],
                    "type": signal_type,
                    "call_id": payload.get("call_id"),
                    "data": data,
                    "created_at": datetime.utcnow().isoformat(),
                }
            )
            ROOM_SIGNAL_EVENTS[access_code] = events[-200:]
            return jsonify({"ok": True})

        events = ROOM_SIGNAL_EVENTS.get(access_code, [])
        if request.args.get("sync") == "1":
            return jsonify({"events": [], "cursor": len(events)})
        after = int(request.args.get("after", 0))
        if after > len(events):
            after = 0
        current_sender_key = _participant_key()
        filtered = []
        for idx, event in enumerate(events, start=1):
            if idx <= after:
                continue
            if event.get("sender_key"):
                if event.get("sender_key") == current_sender_key:
                    continue
            elif event.get("sender_role") == identity["role"]:
                continue
            filtered.append({"id": idx, **event})
        return jsonify({"events": filtered, "cursor": len(events)})

    @app.route("/sessions/room/<access_code>/webrtc-log", methods=["POST"])
    def sessions_room_webrtc_log(access_code):
        session_item = ConversationSession.query.filter_by(access_code=access_code).first_or_404()
        if session_item.status == "deleted":
            return jsonify({"error": "room_deleted"}), 410
        identity = _resolve_room_identity(session_item)
        if not identity:
            return jsonify({"error": "access_denied"}), 403
        payload = request.get_json(silent=True) or {}
        message = str(payload.get("message") or "").strip()
        if message:
            app.logger.warning(
                "WebRTC room=%s role=%s email=%s error=%s",
                access_code,
                identity["role"],
                identity["email"],
                message[:500],
            )
        return jsonify({"ok": True})

    @app.route("/admin", methods=["GET", "POST"])
    @login_required
    def admin_panel():
        if not admin_required():
            flash("Недостаточно прав", "danger")
            return redirect(url_for("dashboard"))

        users = User.query.all()
        ai_setting = AiSetting.query.first()
        whisper_setting = WhisperSetting.query.first()
        runtime_flags = {
            key: bool(app.config.get(key, False))
            for key in RUNTIME_FLAGS_INFO.keys()
        }
        selected_language = _get_site_language()
        runtime_flags_info = {
            key: descriptions.get(selected_language, descriptions.get("ru", ""))
            for key, descriptions in RUNTIME_FLAGS_INFO.items()
        }
        software_info = None
        if current_user.is_owner:
            software_info = {
                "python": sys.version.split(" ")[0],
                "flask": getattr(flask, "__version__", "unknown"),
                "sqlalchemy": getattr(sqlalchemy, "__version__", "unknown"),
                "pymysql": getattr(pymysql, "__version__", "unknown"),
                "platform": platform.platform(),
                "hostname": platform.node(),
                "app_env": os.getenv("FLASK_ENV") or os.getenv("APP_ENV") or "production",
            }

        if request.method == "POST":
            if request.form.get("action") == "update_ai" and owner_required():
                base_url = request.form.get("base_url")
                api_key = request.form.get("api_key")
                model = request.form.get("model")
                if ai_setting:
                    ai_setting.base_url = base_url
                    ai_setting.api_key = api_key
                    ai_setting.model = model
                else:
                    ai_setting = AiSetting(
                        base_url=base_url,
                        api_key=api_key,
                        model=model,
                        owner_id=current_user.id,
                    )
                    db.session.add(ai_setting)
                db.session.commit()
                flash("Настройки ИИ обновлены", "success")

            if request.form.get("action") == "update_whisper" and owner_required():
                base_url = request.form.get("whisper_base_url")
                if whisper_setting:
                    whisper_setting.base_url = base_url
                else:
                    whisper_setting = WhisperSetting(
                        base_url=base_url,
                        owner_id=current_user.id,
                    )
                    db.session.add(whisper_setting)
                db.session.commit()
                flash("Настройки Whisper обновлены", "success")

            if request.form.get("action") == "make_admin":
                target_id = int(request.form.get("user_id"))
                target = User.query.get(target_id)
                if owner_required() and target:
                    admin_role = Role.query.filter_by(name="admin").first()
                    if not admin_role:
                        admin_role = Role(name="admin")
                        db.session.add(admin_role)
                        db.session.flush()
                    if admin_role not in target.roles:
                        target.roles.append(admin_role)
                        db.session.commit()
                        flash("Администратор назначен", "success")
                else:
                    flash("Только владелец может назначать админов", "danger")

            if request.form.get("action") == "remove_admin":
                target_id = int(request.form.get("user_id"))
                target = User.query.get(target_id)
                if owner_required() and target and not target.is_owner:
                    admin_role = Role.query.filter_by(name="admin").first()
                    if admin_role and admin_role in target.roles:
                        target.roles.remove(admin_role)
                        db.session.commit()
                        flash("Права администратора сняты", "success")
                else:
                    flash("Только владелец может удалять админов", "danger")

        return render_template(
            "admin.html",
            users=users,
            ai_setting=ai_setting,
            whisper_setting=whisper_setting,
            runtime_flags=runtime_flags,
            runtime_flags_info=runtime_flags_info,
            software_info=software_info,
        )

    @app.route("/admin/runtime-flags", methods=["POST"])
    @login_required
    def admin_runtime_flags_update():
        if not admin_required():
            return jsonify({"error": "forbidden"}), 403
        payload = request.get_json(silent=True) or {}
        key = (payload.get("key") or "").strip()
        enabled = bool(payload.get("enabled"))
        if key not in RUNTIME_FLAGS_INFO:
            return jsonify({"error": "unknown_flag"}), 400
        setting = RuntimeSetting.query.filter_by(key=key).first()
        if not setting:
            setting = RuntimeSetting(key=key)
            db.session.add(setting)
        setting.value = "true" if enabled else "false"
        app.config[key] = enabled
        db.session.commit()
        return jsonify({"ok": True, "key": key, "enabled": enabled})

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        if request.method == "POST":
            action = request.form.get("action", "profile")
            if action == "palette":
                palette_code = (request.form.get("palette_code") or "default").strip()
                if palette_code not in _theme_palette_codes():
                    flash("Выбранная цветовая схема не найдена.", "danger")
                    return redirect(url_for("settings"))
                _sync_theme_palettes()
                palette = ThemePalette.query.filter_by(code=palette_code).first()
                if not palette:
                    flash("Выбранная цветовая схема не найдена.", "danger")
                    return redirect(url_for("settings"))
                pref = current_user.theme_preference
                if not pref:
                    current_theme = (request.cookies.get("theme") or "light").strip()
                    pref = ThemePreference(
                        user_id=current_user.id,
                        theme=current_theme if current_theme in {"light", "dark"} else "light",
                    )
                    db.session.add(pref)
                pref.theme_palette_id = palette.id
                db.session.commit()
                flash("Цветовая схема обновлена.", "success")
                return redirect(url_for("settings"))
            if action == "study_provider":
                _current_card_provider()
                provider = (request.form.get("card_provider") or "site").strip()
                if provider not in {"site", "anki"}:
                    provider = "site"
                pref = StudyPreference.query.filter_by(user_id=current_user.id).first()
                if not pref:
                    pref = StudyPreference(user_id=current_user.id)
                    db.session.add(pref)
                pref.card_provider = provider
                db.session.commit()
                flash("Провайдер карточек обновлен.", "success")
                return redirect(url_for("settings"))

            new_email = request.form.get("email").lower().strip()
            new_username = request.form.get("username").strip()
            language_id = request.form.get("language_id")
            custom_language = request.form.get("custom_language")
            custom_ai_language = request.form.get("custom_ai_language")
            site_language = (request.form.get("site_language") or "ru").strip().lower()
            if site_language not in TRANSLATIONS:
                site_language = "ru"
            if not _is_valid_email(new_email):
                flash("Введите корректный email с доменом, например user@example.com.", "danger")
                return redirect(url_for("settings"))
            if _email_exists(new_email, exclude_user_id=current_user.id):
                flash("Email уже используется", "danger")
                return redirect(url_for("settings"))
            if _username_exists(new_username, exclude_user_id=current_user.id):
                flash("Имя пользователя уже используется", "danger")
                return redirect(url_for("settings"))
            current_user.email = new_email
            current_user.username = new_username
            current_user.display_name = request.form.get("display_name")
            current_user.gender = request.form.get("gender") or None
            current_user.ai_response_language = request.form.get("ai_response_language", "ru")
            current_user.site_language = site_language
            if custom_ai_language:
                current_user.ai_response_language = custom_ai_language.strip()
            if language_id:
                current_user.native_language_id = int(language_id)
            elif custom_language:
                language_code = custom_language.casefold().strip()
                existing_language = Language.query.filter_by(code=language_code).first()
                if existing_language:
                    current_user.native_language_id = existing_language.id
                else:
                    custom = Language(name=custom_language.strip(), code=language_code)
                    db.session.add(custom)
                    db.session.flush()
                    current_user.native_language_id = custom.id
            if request.form.get("password"):
                current_user.set_password(request.form.get("password"))
            db.session.commit()
            flash("Профиль обновлен", "success")
            response = redirect(url_for("settings"))
            response.set_cookie(
                "site_language",
                site_language,
                max_age=60 * 60 * 24 * 365,
                samesite="Lax",
            )
            return response
        languages = _get_languages_for_ui()
        palettes = _get_theme_palettes_for_settings()
        current_palette = (
            current_user.theme_preference.palette.code
            if current_user.theme_preference and current_user.theme_preference.palette
            else "default"
        )
        ua = (request.user_agent.string or "").lower()
        is_mobile_client = any(marker in ua for marker in ["android", "iphone", "ipad", "mobile"])
        return render_template(
            "settings.html",
            languages=languages,
            default_anki_url=app.config.get("ANKI_CONNECT_URL", "http://localhost:8765"),
            palettes=palettes,
            current_palette=current_palette,
            card_provider=_current_card_provider(),
            is_mobile_client=is_mobile_client,
        )

    @app.route("/api/contacts", methods=["GET"])
    @login_required
    def api_contacts():
        contacts = Contact.query.filter_by(owner_id=current_user.id).all()
        return jsonify(
            [
                {
                    "id": contact.id,
                    "name": contact.name,
                    "interests": contact.interests,
                    "speech_habits": contact.speech_habits,
                    "gender": contact.gender,
                    "language": _language_display_name(_contact_language(contact)),
                    "custom_fields": [
                        {"name": field.field_name, "value": field.field_value}
                        for field in contact.custom_fields
                    ],
                }
                for contact in contacts
            ]
        )

    @app.route("/api/contacts", methods=["POST"])
    @login_required
    def api_create_contact():
        payload = request.get_json() or {}
        contact = Contact(
            owner_id=current_user.id,
            name=payload.get("name"),
            gender=payload.get("gender"),
            language_id=payload.get("language_id") or None,
            interests=payload.get("interests"),
            speech_habits=payload.get("speech_habits"),
            notes=payload.get("notes"),
            contact_type=payload.get("contact_type", "manual"),
        )
        db.session.add(contact)
        db.session.flush()
        for field in payload.get("custom_fields", []):
            db.session.add(
                ContactField(
                    contact_id=contact.id,
                    field_name=field.get("name"),
                    field_value=field.get("value"),
                )
            )
        db.session.commit()
        return jsonify({"status": "ok", "id": contact.id}), 201

    @app.route("/api/learning-fragments", methods=["GET"])
    @login_required
    def api_learning_fragments():
        topic = (request.args.get("topic") or "").strip() or None
        items = _top_learning_fragments(current_user.id, topic=topic, limit=20)
        return jsonify(
            {
                "fragments": [
                    {
                        "id": item.id,
                        "text": item.text,
                        "topic": item.topic,
                        "weight": item.weight,
                        "last_used_at": item.last_used_at.isoformat() if item.last_used_at else None,
                    }
                    for item in items
                ]
            }
        )

    @app.route("/api/learning-fragments", methods=["POST"])
    @login_required
    def api_learning_fragments_upsert():
        payload = request.get_json() or {}
        text = (payload.get("text") or "").strip()
        topic = (payload.get("topic") or "").strip() or None
        if len(text) < 2:
            return jsonify({"error": "fragment_too_short"}), 400
        if len(text) > 500:
            return jsonify({"error": "fragment_too_long"}), 400
        fragment = _upsert_learning_fragment(current_user.id, text, topic=topic)
        db.session.commit()
        return jsonify(
            {
                "ok": True,
                "fragment": {
                    "id": fragment.id,
                    "text": fragment.text,
                    "topic": fragment.topic,
                    "weight": fragment.weight,
                },
            }
        )

    @app.route("/api/learning-fragments/<int:fragment_id>", methods=["DELETE"])
    @login_required
    def api_learning_fragments_delete(fragment_id):
        fragment = LearningFragment.query.filter_by(id=fragment_id, user_id=current_user.id).first_or_404()
        db.session.delete(fragment)
        db.session.commit()
        return jsonify({"ok": True})

    @app.route("/api/study/topics", methods=["GET"])
    @login_required
    def api_study_topics():
        topics = VocabularyTopic.query.filter_by(user_id=current_user.id).order_by(VocabularyTopic.name.asc()).all()
        return jsonify(
            {
                "topics": [
                    {"id": topic.id, "name": topic.name, "color": topic.color}
                    for topic in topics
                ]
            }
        )

    @app.route("/api/study/topics", methods=["POST"])
    @login_required
    def api_study_topics_create():
        payload = request.get_json() or {}
        name = (payload.get("name") or "").strip()
        color = (payload.get("color") or "#6ea8fe").strip()[:30]
        if len(name) < 2:
            return jsonify({"error": "name_too_short"}), 400
        existing = VocabularyTopic.query.filter_by(user_id=current_user.id, name=name).first()
        if existing:
            return jsonify({"ok": True, "topic": {"id": existing.id, "name": existing.name, "color": existing.color}})
        topic = VocabularyTopic(user_id=current_user.id, name=name, color=color or "#6ea8fe")
        db.session.add(topic)
        db.session.commit()
        return jsonify({"ok": True, "topic": {"id": topic.id, "name": topic.name, "color": topic.color}})

    @app.route("/api/study/topics/<int:topic_id>", methods=["DELETE"])
    @login_required
    def api_study_topics_delete(topic_id):
        topic = VocabularyTopic.query.filter_by(id=topic_id, user_id=current_user.id).first_or_404()
        db.session.delete(topic)
        db.session.commit()
        return jsonify({"ok": True})

    @app.route("/api/study/topic-cards", methods=["GET"])
    @login_required
    def api_study_topic_cards():
        topic_id = request.args.get("topic_id", type=int)
        if not topic_id:
            return jsonify({"cards": []})
        topic = VocabularyTopic.query.filter_by(id=topic_id, user_id=current_user.id).first()
        if not topic:
            return jsonify({"cards": []})
        rows = (
            db.session.query(VocabularyItem.term, VocabularyItem.translation)
            .join(VocabularyTopicItem, VocabularyTopicItem.vocabulary_item_id == VocabularyItem.id)
            .filter(VocabularyTopicItem.topic_id == topic.id, VocabularyItem.user_id == current_user.id)
            .order_by(VocabularyItem.updated_at.desc())
            .limit(40)
            .all()
        )
        return jsonify({"cards": [{"term": row.term, "translation": row.translation} for row in rows]})

    @app.route("/api/study/cards/recent", methods=["GET"])
    @login_required
    def api_study_cards_recent():
        cards = (
            VocabularyItem.query.filter_by(user_id=current_user.id)
            .order_by(VocabularyItem.updated_at.desc())
            .limit(20)
            .all()
        )
        return jsonify(
            {
                "cards": [
                    {"id": item.id, "term": item.term, "translation": item.translation}
                    for item in cards
                ]
            }
        )

    @app.route("/api/study/cards/<int:card_id>", methods=["DELETE"])
    @login_required
    def api_study_card_delete(card_id):
        vocab = VocabularyItem.query.filter_by(id=card_id, user_id=current_user.id).first_or_404()
        db.session.delete(vocab)
        db.session.commit()
        return jsonify({"ok": True})

    @app.route("/api/anki/export", methods=["POST"])
    @login_required
    def api_anki_export():
        payload = request.get_json() or {}
        cards = _normalize_cards(payload.get("cards", []))
        csv_io = io.StringIO()
        writer = csv.writer(csv_io)
        writer.writerow(["Front", "Back", "Tags"])
        for card in cards:
            writer.writerow([card.get("front"), card.get("back"), " ".join(card.get("tags", []))])
        csv_io.seek(0)
        return send_file(
            io.BytesIO(csv_io.getvalue().encode("utf-8")),
            mimetype="text/csv",
            as_attachment=True,
            download_name="anki_cards.csv",
        )

    @app.route("/api/study/cards/save", methods=["POST"])
    @login_required
    def api_study_cards_save():
        _ensure_study_tables()
        payload = request.get_json() or {}
        cards = _normalize_cards(payload.get("cards", []))
        topic_id = payload.get("topic_id")
        topic = None
        if topic_id:
            try:
                topic = VocabularyTopic.query.filter_by(id=int(topic_id), user_id=current_user.id).first()
            except (TypeError, ValueError):
                topic = None
        if not cards:
            return jsonify({"error": "no_cards"}), 400
        created = 0
        updated = 0
        unchanged = 0
        for card in cards:
            term = (card.get("front") or "").strip()
            translation = (card.get("back") or "").strip()
            if not term or not translation:
                continue
            vocab = VocabularyItem.query.filter(
                VocabularyItem.user_id == current_user.id,
                db.func.lower(VocabularyItem.term) == term.lower(),
            ).first()
            if not vocab:
                vocab = VocabularyItem(
                    user_id=current_user.id,
                    language_id=current_user.native_language_id,
                    term=term,
                    translation=translation,
                    source_type="manual",
                )
                db.session.add(vocab)
                db.session.flush()
                created += 1
            else:
                if (vocab.translation or "").strip() != translation:
                    vocab.translation = translation
                    updated += 1
                else:
                    unchanged += 1
            if topic and vocab and vocab.id:
                existing_map = VocabularyTopicItem.query.filter_by(
                    topic_id=topic.id, vocabulary_item_id=vocab.id
                ).first()
                if not existing_map:
                    db.session.add(VocabularyTopicItem(topic_id=topic.id, vocabulary_item_id=vocab.id))
            if vocab and vocab.id:
                existing_review = ReviewCard.query.filter_by(vocabulary_item_id=vocab.id).first()
                if not existing_review:
                    db.session.add(
                        ReviewCard(
                            vocabulary_item_id=vocab.id,
                            card_state="new",
                            interval_days=0,
                            ease_factor=2.5,
                            next_review_at=datetime.utcnow(),
                        )
                    )
        db.session.commit()
        return jsonify({"ok": True, "created": created, "updated": updated, "unchanged": unchanged})

    @app.route("/api/ai/suggest_cards", methods=["POST"])
    @login_required
    def api_ai_cards():
        payload = request.get_json() or {}
        prompt = payload.get("prompt", "")
        wishes = (payload.get("wishes") or "").strip()
        back_language_mode = payload.get("back_language_mode", "ai")
        custom_back_language = (payload.get("custom_back_language") or "").strip()
        ai_setting = AiSetting.query.first()
        base_url = (ai_setting.base_url if ai_setting else app.config["OPENAI_BASE_URL"]).rstrip("/")
        api_key = ai_setting.api_key if ai_setting else app.config["OPENAI_API_KEY"]
        model = ai_setting.model if ai_setting else app.config["OPENAI_MODEL"]

        if not api_key:
            return jsonify({"error": "AI key not configured"}), 400

        try:
            context_text = payload.get("context_text", "")
            contact_id = payload.get("contact_id")
            contact_context_text = ""
            learning_topic = (payload.get("learning_topic") or "").strip() or None
            selected_fragments = payload.get("selected_fragments", [])
            back_language = current_user.ai_response_language
            if contact_id:
                contact = Contact.query.filter_by(
                    id=contact_id, owner_id=current_user.id
                ).first()
                if contact:
                    if not learning_topic:
                        learning_topic = contact.name
                    contact_context_text = (
                        f"Интересы: {contact.interests or ''}. "
                        f"Привычки речи: {contact.speech_habits or ''}."
                    )
                    if back_language_mode == "contact":
                        language_item = _contact_language(contact)
                        if language_item:
                            back_language = _language_display_name(language_item)
            if back_language_mode == "custom" and custom_back_language:
                back_language = custom_back_language
            highlighted = []
            if isinstance(selected_fragments, list):
                for item in selected_fragments[:10]:
                    text_item = str(item).strip()
                    if text_item:
                        highlighted.append(text_item[:500])
            for marker_match in re.findall(r"\[\[!(.*?)!\]\]", context_text or "", flags=re.DOTALL):
                marker_text = marker_match.strip()
                if marker_text:
                    highlighted.append(marker_text[:500])
            for fragment_text in highlighted:
                _upsert_learning_fragment(current_user.id, fragment_text, topic=learning_topic)
            fragment_context_rows = []
            for fragment in _top_learning_fragments(current_user.id, topic=learning_topic, limit=8):
                fragment_context_rows.append(f"- {fragment.text} (вес {fragment.weight:.0f})")
            context_parts = []
            if context_text:
                context_parts.append(context_text)
            if contact_context_text:
                context_parts.append(contact_context_text)
            if fragment_context_rows:
                context_parts.append(
                    "Важные пользовательские фрагменты (используй их в первую очередь в карточках):\n"
                    + "\n".join(fragment_context_rows)
                )
            full_context = "\n".join(context_parts)
            if wishes:
                full_context = f"{full_context}\nПожелания пользователя: {wishes}".strip()
            response = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "Создай карточки для изучения языка. "
                                "Отвечай строго в JSON: список объектов с полями "
                                "front, back, tags. Не добавляй пояснений. "
                                f"Поле back пиши на языке: {back_language}. "
                                "Если есть важные пользовательские фрагменты, "
                                "используй их формулировки и лексику приоритетно."
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                f"{prompt}\n\nКонтекст: {full_context}\n\n"
                                f"Ответы на языке: {current_user.ai_response_language}."
                            ),
                        },
                    ],
                },
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            try:
                cards = _parse_ai_cards_content(content)
            except json.JSONDecodeError:
                if app.config.get("EXTERNAL_DEBUG") or app.debug:
                    app.logger.warning("AI cards JSON parse failed: %s", content)
                cards = []
            cards = _normalize_cards(cards)
            if not cards and (app.config.get("EXTERNAL_DEBUG") or app.debug):
                app.logger.warning("AI cards empty result: %s", content)
            if highlighted:
                db.session.commit()
            return jsonify({"cards": cards, "raw": data})
        except (requests.RequestException, KeyError, ValueError, TypeError):
            if app.config.get("EXTERNAL_DEBUG") or app.debug:
                app.logger.exception("AI suggest_cards request failed")
            return jsonify({"error": "ai_unavailable"}), 503

    def _extract_transcript_from_whisper_payload(payload):
        if isinstance(payload, list) and payload:
            return _extract_transcript_from_whisper_payload(payload[0])
        if not isinstance(payload, dict):
            return ""
        if payload.get("error"):
            raise ValueError(payload.get("error"))
        if "data" in payload and payload["data"]:
            return _extract_transcript_from_whisper_payload(payload["data"])
        return payload.get("transcription") or payload.get("text") or ""

    def _read_gradio_event_response(response):
        content_type = response.headers.get("content-type", "")
        if "text/event-stream" not in content_type:
            return response.json()
        last_payload = None
        for raw_line in response.text.splitlines():
            line = raw_line.strip()
            if not line.startswith("data:"):
                continue
            value = line.removeprefix("data:").strip()
            if not value or value == "[DONE]":
                continue
            last_payload = json.loads(value)
        if last_payload is None:
            raise ValueError("empty_gradio_event")
        return last_payload

    def _call_gradio_whisper(base_url, audio_bytes, filename, mimetype):
        upload_error = None
        for upload_path in ("/gradio_api/upload", "/upload"):
            try:
                upload_response = requests.post(
                    f"{base_url}{upload_path}",
                    files={"files": (filename, audio_bytes, mimetype)},
                    timeout=60,
                )
                if upload_response.status_code == 404:
                    continue
                upload_response.raise_for_status()
                upload_data = upload_response.json()
                uploaded_item = upload_data[0] if isinstance(upload_data, list) and upload_data else upload_data
                if isinstance(uploaded_item, dict):
                    uploaded_path = uploaded_item.get("path") or uploaded_item.get("name")
                else:
                    uploaded_path = uploaded_item
                if not uploaded_path:
                    continue
                file_payload = {
                    "path": uploaded_path,
                    "orig_name": filename,
                    "meta": {"_type": "gradio.FileData"},
                }
                break
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                upload_error = exc
        else:
            if upload_error:
                raise upload_error
            raise requests.HTTPError("No Gradio upload endpoint found")

        for predict_path in ("/gradio_api/call/predict", "/call/predict"):
            response = requests.post(
                f"{base_url}{predict_path}",
                json={"data": [file_payload]},
                timeout=60,
            )
            if response.status_code == 404:
                continue
            response.raise_for_status()
            event_id = response.json().get("event_id")
            if not event_id:
                return response.json()
            event_response = requests.get(f"{base_url}{predict_path}/{event_id}", timeout=120)
            event_response.raise_for_status()
            return _read_gradio_event_response(event_response)

        for predict_path in ("/gradio_api/run/predict", "/run/predict", "/gradio_api/api/predict", "/api/predict"):
            response = requests.post(
                f"{base_url}{predict_path}",
                json={"data": [file_payload]},
                timeout=120,
            )
            if response.status_code == 404:
                continue
            response.raise_for_status()
            return response.json()
        raise requests.HTTPError("No Gradio prediction endpoint found")

    @app.route("/api/transcribe", methods=["POST"])
    @login_required
    def api_transcribe():
        audio = request.files.get("audio")
        if not audio:
            return jsonify({"error": "no audio"}), 400
        allowed_ext = {"wav", "mp3", "m4a", "flac", "ogg", "opus", "webm"}
        filename = audio.filename or "recorded.webm"
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in allowed_ext:
            return jsonify({"error": "invalid_audio_extension"}), 400
        if audio.mimetype and not (
            audio.mimetype.startswith("audio/")
            or audio.mimetype in {"application/ogg", "video/ogg", "video/webm"}
        ):
            return jsonify({"error": "invalid_audio_type"}), 400
        audio_bytes = audio.read()
        if not audio_bytes:
            return jsonify({"error": "empty_audio"}), 400
        mimetype = audio.mimetype or "application/octet-stream"
        whisper_setting = WhisperSetting.query.first()
        base_url = (whisper_setting.base_url if whisper_setting else app.config["WHISPER_BASE_URL"]).rstrip("/")
        try:
            response = requests.post(
                f"{base_url}/transcribe",
                files={"audio": (filename, audio_bytes, mimetype)},
                timeout=120,
            )
            if response.status_code == 404:
                data = _call_gradio_whisper(base_url, audio_bytes, filename, mimetype)
            else:
                response.raise_for_status()
                data = response.json()
            transcript = _extract_transcript_from_whisper_payload(data)
            return jsonify({"transcript": transcript})
        except (requests.RequestException, ValueError, KeyError, TypeError):
            if app.config.get("EXTERNAL_DEBUG") or app.debug:
                app.logger.exception("Whisper request failed")
            return jsonify({"error": "whisper_unavailable"}), 503

    @app.route("/api/ai/check_text", methods=["POST"])
    @login_required
    def api_ai_check_text():
        payload = request.get_json() or {}
        text = payload.get("text", "")
        ai_setting = AiSetting.query.first()
        base_url = (ai_setting.base_url if ai_setting else app.config["OPENAI_BASE_URL"]).rstrip("/")
        api_key = ai_setting.api_key if ai_setting else app.config["OPENAI_API_KEY"]
        model = ai_setting.model if ai_setting else app.config["OPENAI_MODEL"]

        if not api_key:
            return jsonify({"error": "AI key not configured"}), 400

        try:
            response = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "Проверь текст на ошибки и предложи исправления. "
                                "Отвечай без вопросов и без приглашения уточнить. "
                                f"Пиши на языке: {current_user.ai_response_language}."
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                f"{text}\n\nОтвет на языке: {current_user.ai_response_language}."
                            ),
                        },
                    ],
                },
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()
            message = data["choices"][0]["message"]["content"]
            return jsonify({"result": message})
        except (requests.RequestException, KeyError, ValueError, TypeError):
            if app.config.get("EXTERNAL_DEBUG") or app.debug:
                app.logger.exception("AI check_text request failed")
            return jsonify({"error": "ai_unavailable"}), 503

    @app.route("/api/ai/topics", methods=["POST"])
    @login_required
    def api_ai_topics():
        payload = request.get_json() or {}
        contact_id = payload.get("contact_id")
        topics_count = payload.get("count", 5)
        wishes = (payload.get("wishes") or "").strip()
        contact = None
        interests = ""
        habits = ""
        if contact_id:
            contact = Contact.query.filter_by(id=contact_id, owner_id=current_user.id).first()
        if contact:
            interests = contact.interests or ""
            habits = contact.speech_habits or ""

        ai_setting = AiSetting.query.first()
        base_url = (ai_setting.base_url if ai_setting else app.config["OPENAI_BASE_URL"]).rstrip("/")
        api_key = ai_setting.api_key if ai_setting else app.config["OPENAI_API_KEY"]
        model = ai_setting.model if ai_setting else app.config["OPENAI_MODEL"]

        if not api_key:
            return jsonify({"error": "AI key not configured"}), 400

        try:
            response = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "Предложи темы для разговора. "
                                "Отвечай списком пунктов без вопросов. "
                                f"Пиши на языке: {current_user.ai_response_language}."
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                f"Собеседник интересуется: {interests}. "
                                f"Привычки речи: {habits}. "
                                f"Пожелания: {wishes}. "
                                f"Дай {topics_count} тем. "
                                f"Ответ на языке: {current_user.ai_response_language}."
                            ),
                        },
                    ],
                },
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()
            message = data["choices"][0]["message"]["content"]
            topics = [line.strip("-• ").strip() for line in message.splitlines() if line.strip()]
            return jsonify({"topics": topics})
        except (requests.RequestException, KeyError, ValueError, TypeError):
            if app.config.get("EXTERNAL_DEBUG") or app.debug:
                app.logger.exception("AI topics request failed")
            return jsonify({"error": "ai_unavailable"}), 503

    @app.route("/api/anki/connect", methods=["POST"])
    @login_required
    def api_anki_connect():
        payload = request.get_json() or {}
        cards = _normalize_cards(payload.get("cards", []))
        if not cards:
            if app.config.get("EXTERNAL_DEBUG") or app.debug:
                app.logger.warning("AnkiConnect no cards payload: %s", payload)
            return jsonify({"error": "no_cards"}), 400
        notes = []
        for card in cards:
            notes.append(
                {
                    "deckName": payload.get("deck", "Default"),
                    "modelName": payload.get("model", "Basic"),
                    "fields": {"Front": card.get("front"), "Back": card.get("back")},
                    "tags": card.get("tags", []),
                }
            )
        try:
            anki_url = payload.get("anki_url") or app.config["ANKI_CONNECT_URL"]
            response = requests.post(
                anki_url,
                json={"action": "addNotes", "version": 6, "params": {"notes": notes}},
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()
            if data.get("error"):
                error_text = str(data.get("error"))
                if app.config.get("EXTERNAL_DEBUG") or app.debug:
                    app.logger.warning(
                        "AnkiConnect returned error. request_notes=%s response=%s",
                        notes,
                        data,
                    )
                if "model was not found" in error_text:
                    return jsonify({"error": "anki_model_not_found", "details": data.get("error")}), 400
                return jsonify({"error": data["error"]}), 400
            return jsonify({"result": data.get("result")})
        except requests.RequestException:
            if app.config.get("EXTERNAL_DEBUG") or app.debug:
                app.logger.exception("AnkiConnect request failed")
            return jsonify({"error": "anki_unavailable"}), 503

    @app.route("/api/theme", methods=["POST"])
    @login_required
    def api_theme():
        payload = request.get_json() or {}
        theme = payload.get("theme", "light")
        pref = current_user.theme_preference
        if pref:
            pref.theme = theme
        else:
            pref = ThemePreference(user_id=current_user.id, theme=theme)
            db.session.add(pref)
        db.session.commit()
        return jsonify({"status": "ok"})

    @app.route("/api/translate", methods=["POST"])
    @login_required
    def api_translate():
        payload = request.get_json() or {}
        text = payload.get("text", "")
        target = payload.get("target", "ru")
        translated = _translate_text(text, target)
        return jsonify({"translated": translated})

    def _translate_text(text, target):
        try:
            from googletrans import Translator

            translator = Translator()
            return translator.translate(text, dest=target).text
        except Exception:
            return text

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=True)
