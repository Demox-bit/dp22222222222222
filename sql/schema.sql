-- Languages
CREATE TABLE languages (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  code VARCHAR(20) NOT NULL UNIQUE
);


-- Seed languages
INSERT INTO languages (name, code) VALUES
('Русский', 'ru'),
('English', 'en'),
('Deutsch', 'de'),
('Français', 'fr'),
('Español', 'es'),
('Italiano', 'it'),
('Português', 'pt'),
('中文', 'zh'),
('日本語', 'ja'),
('한국어', 'ko');

-- Users
CREATE TABLE users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(255) NOT NULL UNIQUE,
  username VARCHAR(80) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  display_name VARCHAR(120),
  gender VARCHAR(30),
  native_language_id INT,
  site_language VARCHAR(10) DEFAULT 'ru',
  ai_response_language VARCHAR(80) DEFAULT 'ru',
  is_verified BOOLEAN DEFAULT FALSE,
  is_owner BOOLEAN DEFAULT FALSE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (native_language_id) REFERENCES languages(id)
);

CREATE TABLE roles (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE user_roles (
  user_id INT NOT NULL,
  role_id INT NOT NULL,
  PRIMARY KEY (user_id, role_id),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE
);

CREATE TABLE email_verifications (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  token VARCHAR(120) NOT NULL UNIQUE,
  expires_at DATETIME NOT NULL,
  used_at DATETIME,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Contacts
CREATE TABLE contacts (
  id INT AUTO_INCREMENT PRIMARY KEY,
  owner_id INT NOT NULL,
  name VARCHAR(120) NOT NULL,
  gender VARCHAR(30),
  language_id INT,
  interests TEXT,
  speech_habits TEXT,
  notes TEXT,
  contact_type VARCHAR(20) DEFAULT 'manual',
  linked_user_id INT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (language_id) REFERENCES languages(id) ON DELETE SET NULL,
  FOREIGN KEY (linked_user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE contact_fields (
  id INT AUTO_INCREMENT PRIMARY KEY,
  contact_id INT NOT NULL,
  field_name VARCHAR(120) NOT NULL,
  field_value TEXT,
  FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE
);

-- Preparation
CREATE TABLE preparation_sessions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  contact_id INT,
  transcript_text TEXT,
  corrected_text TEXT,
  corrections_json JSON,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE SET NULL
);

-- Sessions
CREATE TABLE conversation_sessions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  host_id INT NOT NULL,
  guest_email VARCHAR(255),
  guest_user_id INT,
  access_code VARCHAR(12) UNIQUE,
  status VARCHAR(30) DEFAULT 'scheduled',
  starts_at DATETIME,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (host_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (guest_user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE messages (
  id INT AUTO_INCREMENT PRIMARY KEY,
  session_id INT NOT NULL,
  sender_id INT,
  body TEXT NOT NULL,
  translated_text TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (session_id) REFERENCES conversation_sessions(id) ON DELETE CASCADE,
  FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE room_message_reactions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  access_code VARCHAR(12) NOT NULL,
  room_message_id INT NOT NULL,
  participant_email VARCHAR(255) NOT NULL,
  emoji VARCHAR(16) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_room_reaction_user (access_code, room_message_id, participant_email, emoji),
  INDEX idx_room_reactions_message (access_code, room_message_id)
);

-- Feedback
CREATE TABLE session_feedback (
  id INT AUTO_INCREMENT PRIMARY KEY,
  conversation_session_id INT NOT NULL,
  from_user_id INT NOT NULL,
  to_user_id INT,
  to_email VARCHAR(255),
  fluency_score TINYINT NOT NULL,
  clarity_score TINYINT NOT NULL,
  grammar_score TINYINT NOT NULL,
  comment TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_session_feedback_author (conversation_session_id, from_user_id),
  FOREIGN KEY (conversation_session_id) REFERENCES conversation_sessions(id) ON DELETE CASCADE,
  FOREIGN KEY (from_user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (to_user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE feedback_tags (
  id INT AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(40) NOT NULL UNIQUE,
  name VARCHAR(120) NOT NULL,
  category VARCHAR(30) NOT NULL DEFAULT 'advice',
  target_type VARCHAR(20) NOT NULL DEFAULT 'peer'
);

CREATE TABLE session_feedback_tag_map (
  feedback_id INT NOT NULL,
  tag_id INT NOT NULL,
  weight SMALLINT DEFAULT 1,
  PRIMARY KEY (feedback_id, tag_id),
  FOREIGN KEY (feedback_id) REFERENCES session_feedback(id) ON DELETE CASCADE,
  FOREIGN KEY (tag_id) REFERENCES feedback_tags(id) ON DELETE CASCADE
);

CREATE TABLE runtime_settings (
  id INT AUTO_INCREMENT PRIMARY KEY,
  `key` VARCHAR(80) NOT NULL UNIQUE,
  `value` VARCHAR(20) NOT NULL DEFAULT 'false',
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Goals
CREATE TABLE learning_goals (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  title VARCHAR(255) NOT NULL,
  goal_type VARCHAR(40) NOT NULL DEFAULT 'custom',
  target_value INT,
  deadline_at DATETIME,
  status VARCHAR(30) NOT NULL DEFAULT 'active',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE goal_tasks (
  id INT AUTO_INCREMENT PRIMARY KEY,
  goal_id INT NOT NULL,
  title VARCHAR(255) NOT NULL,
  description TEXT,
  due_at DATETIME,
  priority TINYINT DEFAULT 2,
  status VARCHAR(30) NOT NULL DEFAULT 'todo',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (goal_id) REFERENCES learning_goals(id) ON DELETE CASCADE
);

CREATE TABLE task_completions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  task_id INT NOT NULL,
  user_id INT NOT NULL,
  completed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  evidence_type VARCHAR(30) NOT NULL DEFAULT 'manual',
  conversation_session_id INT,
  preparation_session_id INT,
  notes TEXT,
  FOREIGN KEY (task_id) REFERENCES goal_tasks(id) ON DELETE CASCADE,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (conversation_session_id) REFERENCES conversation_sessions(id) ON DELETE SET NULL,
  FOREIGN KEY (preparation_session_id) REFERENCES preparation_sessions(id) ON DELETE SET NULL
);

CREATE TABLE goal_metrics (
  id INT AUTO_INCREMENT PRIMARY KEY,
  goal_id INT NOT NULL,
  metric_date DATE NOT NULL,
  metric_name VARCHAR(80) NOT NULL,
  metric_value DECIMAL(10,2) NOT NULL DEFAULT 0,
  UNIQUE KEY uq_goal_metric_day (goal_id, metric_date, metric_name),
  FOREIGN KEY (goal_id) REFERENCES learning_goals(id) ON DELETE CASCADE
);

CREATE TABLE study_preferences (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  card_provider VARCHAR(20) NOT NULL DEFAULT 'site',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Study SRS
CREATE TABLE vocabulary_items (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  language_id INT,
  term VARCHAR(255) NOT NULL,
  translation VARCHAR(255) NOT NULL,
  example_sentence TEXT,
  source_type VARCHAR(30) NOT NULL DEFAULT 'manual',
  source_message_id INT,
  source_prep_session_id INT,
  difficulty TINYINT DEFAULT 3,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_vocab_user_term (user_id, term),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (language_id) REFERENCES languages(id) ON DELETE SET NULL,
  FOREIGN KEY (source_message_id) REFERENCES messages(id) ON DELETE SET NULL,
  FOREIGN KEY (source_prep_session_id) REFERENCES preparation_sessions(id) ON DELETE SET NULL
);

CREATE TABLE review_cards (
  id INT AUTO_INCREMENT PRIMARY KEY,
  vocabulary_item_id INT NOT NULL,
  card_state VARCHAR(30) NOT NULL DEFAULT 'new',
  interval_days INT DEFAULT 0,
  ease_factor DECIMAL(4,2) DEFAULT 2.50,
  next_review_at DATETIME,
  last_review_at DATETIME,
  lapses_count INT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (vocabulary_item_id) REFERENCES vocabulary_items(id) ON DELETE CASCADE
);

CREATE TABLE review_attempts (
  id INT AUTO_INCREMENT PRIMARY KEY,
  review_card_id INT NOT NULL,
  attempted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  grade VARCHAR(20) NOT NULL,
  response_ms INT,
  session_id INT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (review_card_id) REFERENCES review_cards(id) ON DELETE CASCADE,
  FOREIGN KEY (session_id) REFERENCES conversation_sessions(id) ON DELETE SET NULL
);

CREATE TABLE vocabulary_topics (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  name VARCHAR(120) NOT NULL,
  color VARCHAR(30) DEFAULT '#6ea8fe',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_vocab_topic_user_name (user_id, name),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE vocabulary_topic_items (
  topic_id INT NOT NULL,
  vocabulary_item_id INT NOT NULL,
  PRIMARY KEY (topic_id, vocabulary_item_id),
  FOREIGN KEY (topic_id) REFERENCES vocabulary_topics(id) ON DELETE CASCADE,
  FOREIGN KEY (vocabulary_item_id) REFERENCES vocabulary_items(id) ON DELETE CASCADE
);

CREATE TABLE interaction_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT,
  action VARCHAR(120) NOT NULL,
  payload JSON,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- AI settings
CREATE TABLE ai_settings (
  id INT AUTO_INCREMENT PRIMARY KEY,
  base_url VARCHAR(255) NOT NULL,
  api_key VARCHAR(255) NOT NULL,
  model VARCHAR(120) NOT NULL,
  owner_id INT NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE whisper_settings (
  id INT AUTO_INCREMENT PRIMARY KEY,
  base_url VARCHAR(255) NOT NULL,
  owner_id INT NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Themes
CREATE TABLE theme_palettes (
  id INT AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(40) NOT NULL UNIQUE,
  name VARCHAR(80) NOT NULL
);

CREATE TABLE theme_preferences (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  theme VARCHAR(20) DEFAULT 'light',
  theme_palette_id INT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (theme_palette_id) REFERENCES theme_palettes(id) ON DELETE SET NULL
);

CREATE TABLE preparation_session_versions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  preparation_session_id INT NOT NULL,
  transcript_text TEXT,
  corrected_text TEXT,
  source VARCHAR(40) DEFAULT 'manual',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (preparation_session_id) REFERENCES preparation_sessions(id) ON DELETE CASCADE
);

CREATE TABLE learning_fragments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  text TEXT NOT NULL,
  topic VARCHAR(120),
  weight DOUBLE DEFAULT 1.0,
  last_used_at DATETIME,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX idx_learning_fragments_user_topic_weight
  ON learning_fragments(user_id, topic, weight);

-- Automation
DELIMITER $$
CREATE TRIGGER trg_log_contact_insert
AFTER INSERT ON contacts
FOR EACH ROW
BEGIN
  INSERT INTO interaction_logs(user_id, action, payload)
  VALUES (NEW.owner_id, 'contact_created', JSON_OBJECT('contact_id', NEW.id, 'name', NEW.name));
END$$

CREATE TRIGGER trg_log_message_insert
AFTER INSERT ON messages
FOR EACH ROW
BEGIN
  INSERT INTO interaction_logs(user_id, action, payload)
  VALUES (NEW.sender_id, 'message_sent', JSON_OBJECT('session_id', NEW.session_id));
END$$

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
END$$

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
END$$

CREATE TRIGGER trg_log_session_feedback_insert
AFTER INSERT ON session_feedback
FOR EACH ROW
BEGIN
  INSERT INTO interaction_logs(user_id, action, payload)
  VALUES (
    NEW.from_user_id,
    'session_feedback_created',
    JSON_OBJECT('session_id', NEW.conversation_session_id, 'feedback_id', NEW.id)
  );
END$$

CREATE TRIGGER trg_log_prep_update
AFTER UPDATE ON preparation_sessions
FOR EACH ROW
BEGIN
  INSERT INTO interaction_logs(user_id, action, payload)
  VALUES (NEW.user_id, 'prep_updated', JSON_OBJECT('prep_id', NEW.id));
END$$

CREATE TRIGGER trg_log_theme_update
AFTER UPDATE ON theme_preferences
FOR EACH ROW
BEGIN
  INSERT INTO interaction_logs(user_id, action, payload)
  VALUES (NEW.user_id, 'theme_updated', JSON_OBJECT('theme', NEW.theme));
END$$

CREATE TRIGGER trg_learning_fragments_bump_weight
BEFORE UPDATE ON learning_fragments
FOR EACH ROW
BEGIN
  IF NEW.text = OLD.text AND NEW.topic = OLD.topic THEN
    SET NEW.weight = GREATEST(OLD.weight + 1, NEW.weight);
  END IF;
END$$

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
END$$

CREATE TRIGGER trg_create_review_card_from_vocab
AFTER INSERT ON vocabulary_items
FOR EACH ROW
BEGIN
  INSERT INTO review_cards (vocabulary_item_id, card_state, interval_days, ease_factor, next_review_at)
  SELECT NEW.id, 'new', 0, 2.50, CURRENT_TIMESTAMP
  FROM DUAL
  WHERE NOT EXISTS (
    SELECT 1 FROM review_cards rc WHERE rc.vocabulary_item_id = NEW.id
  );
END$$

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
END$$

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
) review_stats ON review_stats.user_id = u.id$$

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
END$$
DELIMITER ;
