import os
from dotenv import load_dotenv
load_dotenv(override=True)

class Settings:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

    # Database — PostgreSQL required, no SQLite fallback
    DATABASE_URL = os.getenv("DATABASE_URL")
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL environment variable is not set. "
            "Please set it to a PostgreSQL connection string in your .env file. "
            "Example: DATABASE_URL=postgresql://user:pass@host:5432/dbname"
        )

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash")

    # --- Multi-provider LLM Router ---
    # Groq: fast JSON parsing/extraction (Llama 3.1)
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
    # OpenRouter: heavy text / overflow fallback (free tier)
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
    OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free")
    # Local Ollama: zero-cost simple tasks (reminders, short chat)
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    OLLAMA_ENABLED = os.getenv("OLLAMA_ENABLED", "true").lower() == "true"
    # Default to the local dev frontend origins. Browsers reject allow_origins="*"
    # when credentials (cookies) are used, so never default to "*".
    CORS_ORIGINS = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM")

    # Object storage (Supabase S3)
    S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL")
    S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY")
    S3_SECRET_KEY = os.getenv("S3_SECRET_KEY")
    S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "receipts")
    S3_REGION = os.getenv("S3_REGION", "ap-southeast-2")

    # --- Authentication ---
    # Backend-only signing secret for JWT access tokens. NEVER expose via NEXT_PUBLIC_*.
    JWT_SECRET = os.getenv("JWT_SECRET")
    if not JWT_SECRET:
        raise RuntimeError(
            "JWT_SECRET environment variable is not set. "
            "Generate a strong random secret, e.g.: python -c \"import secrets; print(secrets.token_urlsafe(64))\""
        )
    JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "30"))
    # Cookie settings
    COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"  # True in production (HTTPS)
    COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax")
    REFRESH_COOKIE_NAME = os.getenv("REFRESH_COOKIE_NAME", "verity_refresh")
    # Environment flag
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

    # --- Google OAuth (optional) ---
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
    GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI")

    # Rate limiting (disabled in tests)
    RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"

settings = Settings()
