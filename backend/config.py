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
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM")

    # Object storage (Supabase S3)
    S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL")
    S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY")
    S3_SECRET_KEY = os.getenv("S3_SECRET_KEY")
    S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "receipts")
    S3_REGION = os.getenv("S3_REGION", "ap-southeast-2")

settings = Settings()
