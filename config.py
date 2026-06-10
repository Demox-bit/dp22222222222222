import os

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "mysql+pymysql://lingo_user:lingo_pass@localhost:3306/lingo_bridge",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MAIL_SERVER = os.environ.get("MAIL_SERVER", "localhost")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 1025))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "false").lower() == "true"
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "noreply@lingobridge.local")

    MAIL_DEBUG = os.environ.get("MAIL_DEBUG", "true").lower() == "true"
    OWNER_EMAIL = os.environ.get("OWNER_EMAIL", "owner@lingobridge.local")

    OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://g4f.space/v1")
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "g4f_u_mp5e6x_be18c82a4e3dd77db5131da0a6c4aadd57a23786d583f65f_193ab30c")
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "auto")

    WHISPER_BASE_URL = os.environ.get("WHISPER_BASE_URL", "http://localhost:9000")
    EXTERNAL_DEBUG = os.environ.get("EXTERNAL_DEBUG", "false").lower() == "true"
    ANKI_CONNECT_URL = os.environ.get("ANKI_CONNECT_URL", "http://localhost:8765")
