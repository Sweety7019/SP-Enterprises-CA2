"""Database configuration. Credentials are never hard-coded.

Lookup order: Streamlit secrets -> environment variables (MYSQL_HOST, ...) ->
.streamlit/secrets.toml (used by the command-line import script).
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_CSV = ROOT / "data" / "SP_Enterprises_Dataset.csv"
SCHEMA_SQL = ROOT / "schema.sql"


def get_mysql_config() -> dict:
    try:
        import streamlit as st
        if "mysql" in st.secrets:
            return dict(st.secrets["mysql"])
    except Exception:
        pass
    if os.getenv("MYSQL_HOST"):
        return {
            "host": os.environ["MYSQL_HOST"], "port": int(os.getenv("MYSQL_PORT", 3306)),
            "user": os.getenv("MYSQL_USER", "root"), "password": os.getenv("MYSQL_PASSWORD", ""),
            "database": os.getenv("MYSQL_DATABASE", "sp_enterprises"),
        }
    toml_path = ROOT / ".streamlit" / "secrets.toml"
    if toml_path.exists():
        try:
            import tomllib
        except ModuleNotFoundError:  # Python < 3.11
            import tomli as tomllib
        with open(toml_path, "rb") as fh:
            return dict(tomllib.load(fh)["mysql"])
    raise RuntimeError("MySQL credentials not found. Create .streamlit/secrets.toml (see secrets.toml.example).")


def make_engine():
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    cfg = get_mysql_config()
    url = URL.create("mysql+mysqlconnector", username=cfg["user"], password=cfg["password"],
                     host=cfg["host"], port=int(cfg.get("port", 3306)), database=cfg["database"])
    connect_args = {"ssl_ca": cfg["ssl_ca"]} if cfg.get("ssl_ca") else {}
    return create_engine(url, pool_pre_ping=True, pool_recycle=1800, connect_args=connect_args)
