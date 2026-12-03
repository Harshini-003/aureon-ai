import os

os.environ.setdefault("DATABASE_URL", "mysql+pymysql://unused:unused@127.0.0.1:3306/unused")
os.environ.setdefault("JWT_SECRET", "pytest-local-only-signing-key-0123456789")
os.environ.setdefault("EMBEDDING_MODE", "lexical")
