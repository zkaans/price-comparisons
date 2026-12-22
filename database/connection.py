import os
from pathlib import Path
import ssl
import pymysql

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:
    pass


def _ssl_config():
    ca_path = os.getenv("DB_SSL_CA", "").strip()
    ssl_mode = os.getenv("DB_SSL", "").strip().lower()
    if ca_path:
        return ssl.create_default_context(cafile=ca_path)
    if ssl_mode in {"1", "true", "yes", "require"}:
        return ssl.create_default_context()
    return None


def get_connection():
    try:
        return pymysql.connect(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", "root"),
            database=os.getenv("DB_NAME", "pricewise"),
            charset="utf8mb4",
            connect_timeout=5,
            read_timeout=10,
            write_timeout=10,
            init_command="SET time_zone = '+00:00'",
            cursorclass=pymysql.cursors.DictCursor,
            ssl=_ssl_config(),
        )
    except (pymysql.err.OperationalError, pymysql.err.InterfaceError):
        raise ConnectionError("Database unavailable") from None
