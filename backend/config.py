import os
from dotenv import load_dotenv
load_dotenv()

class Settings:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

    # Environment flag for production checks
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
    IS_PRODUCTION = ENVIRONMENT.lower() == "production"

    # --- Authentication ---
    # Backend-only signing secret for JWT access tokens. NEVER expose via NEXT_PUBLIC_*.
    # Accept SECRET_KEY / JWT_SECRET_KEY as legacy aliases so existing deployments keep working.
    JWT_SECRET = (
        os.getenv("JWT_SECRET")
        or os.getenv("JWT_SECRET_KEY")
        or os.getenv("SECRET_KEY")
    )
    if not JWT_SECRET:
        raise RuntimeError(
            "JWT_SECRET environment variable is not set. "
            "Generate a strong random secret, e.g.: python -c \"import secrets; print(secrets.token_urlsafe(64))\""
        )
    JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "30"))

    # Database — PostgreSQL or SQLite fallback for local development
    DATABASE_URL = os.getenv("DATABASE_URL")
    if not DATABASE_URL:
        BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        DATABASE_URL = f"sqlite:///{os.path.join(BASE_DIR, 'verity.db')}"

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash")

    # --- AI reliability controls ---
    # live       : normal operation (cache -> providers)
    # cache_only : serve cached AI results; never spend quota (demos, QA)
    # off        : never call providers; deterministic/template paths only
    AI_MODE = os.getenv("AI_MODE", "live")
    # Hard timeout per provider call so one slow provider can't stall a request.
    AI_CALL_TIMEOUT_SECONDS = int(os.getenv("AI_CALL_TIMEOUT_SECONDS", "45"))
    # Soft per-process daily request ceilings. When a provider hits its ceiling,
    # the router stops offering it calls for the rest of the UTC day instead of
    # firing doomed requests at an exhausted quota.
    AI_DAILY_LIMIT_GEMINI = int(os.getenv("AI_DAILY_LIMIT_GEMINI", "200"))
    AI_DAILY_LIMIT_GROQ = int(os.getenv("AI_DAILY_LIMIT_GROQ", "10000"))
    AI_DAILY_LIMIT_OPENROUTER = int(os.getenv("AI_DAILY_LIMIT_OPENROUTER", "1000"))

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

    # CORS - MUST be restricted in production.
    # Browsers reject allow_origins="*" when credentials (cookies) are used,
    # so never default to "*".
    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if o.strip()
    ]

    if IS_PRODUCTION:
        if "*" in CORS_ORIGINS:
            raise RuntimeError(
                "CRITICAL: CORS is set to allow all origins (*) in production environment. "
                "This is a critical security vulnerability that enables CSRF attacks. "
                "Set CORS_ORIGINS to specific trusted domains (e.g., 'https://yourdomain.com')."
            )
        for origin in CORS_ORIGINS:
            if origin.strip() and not origin.strip().startswith("https://"):
                raise RuntimeError(
                    f"CRITICAL: Non-HTTPS CORS origin detected in production: {origin}. "
                    "All origins must use HTTPS in production to prevent man-in-the-middle attacks."
                )

    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM")

    # Object storage (Supabase S3)
    S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL")
    S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY")
    S3_SECRET_KEY = os.getenv("S3_SECRET_KEY")
    S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "receipts")
    S3_REGION = os.getenv("S3_REGION", "ap-southeast-2")

    # Cookie settings (default Secure=true in production)
    COOKIE_SECURE = os.getenv(
        "COOKIE_SECURE",
        "true" if IS_PRODUCTION else "false",
    ).lower() == "true"
    COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax")
    REFRESH_COOKIE_NAME = os.getenv("REFRESH_COOKIE_NAME", "verity_refresh")

    # --- Google OAuth (optional) ---
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
    GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI")

    # Rate limiting (disabled in tests)
    RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"

    # --- Upload & OCR configuration ---
    MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(15 * 1024 * 1024)))
    INVOICE_TOTAL_TOLERANCE = float(os.getenv("INVOICE_TOTAL_TOLERANCE", "2.0"))
    TESSERACT_CMD = os.getenv("TESSERACT_CMD")
    OCR_ENABLE_EASYOCR_FALLBACK = os.getenv("OCR_ENABLE_EASYOCR_FALLBACK", "true").lower() == "true"

    # --- LLM retry configuration ---
    LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "3"))
    LLM_RETRY_BASE_DELAY = float(os.getenv("LLM_RETRY_BASE_DELAY", "0.5"))
    LLM_RETRY_MAX_DELAY = float(os.getenv("LLM_RETRY_MAX_DELAY", "8.0"))

    # --- Background worker configuration ---
    EMBEDDED_WORKER_ENABLED = os.getenv("EMBEDDED_WORKER_ENABLED", "true").lower() == "true"
    WORKER_POLL_INTERVAL_SECONDS = float(os.getenv("WORKER_POLL_INTERVAL_SECONDS", "1.0"))
    WORKER_MAX_CONCURRENCY = int(os.getenv("WORKER_MAX_CONCURRENCY", "2"))
    JOB_TIMEOUT_SECONDS = int(os.getenv("JOB_TIMEOUT_SECONDS", "180"))

    # Demo-data seeding on startup when the database has no businesses.
    # Defaults ON in development, OFF in production (opt in with AUTO_SEED=true).
    AUTO_SEED = os.getenv(
        "AUTO_SEED",
        "false" if IS_PRODUCTION else "true",
    ).lower() == "true"

settings = Settings()
