import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import errorcode, pooling


load_dotenv(Path(__file__).resolve().parent / ".env")


_connection_pool: pooling.MySQLConnectionPool | None = None


def _db_config() -> dict[str, Any]:
    return {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "database": os.getenv("MYSQL_DATABASE", "classicmodels"),
    }


def get_pool() -> pooling.MySQLConnectionPool:
    global _connection_pool
    if _connection_pool is None:
        try:
            _connection_pool = pooling.MySQLConnectionPool(
                pool_name="classicmodels_pool",
                pool_size=5,
                pool_reset_session=True,
                **_db_config(),
            )
        except mysql.connector.Error as exc:
            if exc.errno == errorcode.ER_ACCESS_DENIED_ERROR:
                raise RuntimeError(
                    "MySQL authentication failed. Check MYSQL_USER and MYSQL_PASSWORD in .env."
                ) from exc
            raise
    return _connection_pool


@contextmanager
def get_connection():
    conn = get_pool().get_connection()
    try:
        yield conn
    finally:
        conn.close()


def fetch_all(query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with get_connection() as conn:
        with conn.cursor(dictionary=True) as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()


def fetch_one(query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    with get_connection() as conn:
        with conn.cursor(dictionary=True) as cursor:
            cursor.execute(query, params)
            return cursor.fetchone()
