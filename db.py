import os
from contextlib import contextmanager
from datetime import datetime
import mysql.connector


def format_ts(value):
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return value


def _load_dotenv(path=".env"):
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


_load_dotenv()


def get_mysql_config(include_db=True):
    cfg = {
        "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "autocommit": False,
    }
    if include_db:
        cfg["database"] = os.getenv("MYSQL_DB", "metroflow")
    return cfg


def get_db_connection():
    return mysql.connector.connect(**get_mysql_config(include_db=True))


@contextmanager
def db_session():
    conn = get_db_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_simulated_coaches():
    from config import COACHES

    with db_session() as conn:
        cur = conn.cursor()

        for coach_id, config in COACHES.items():
            cur.execute(
                "INSERT IGNORE INTO simulated_occupancy (coach_id, capacity) VALUES (%s, %s)",
                (coach_id, config["capacity"])
            )

        cur.close()


def ensure_database_and_tables():
    db_name = os.getenv("MYSQL_DB", "metroflow")
    root_conn = mysql.connector.connect(**get_mysql_config(include_db=False))
    cur = root_conn.cursor()
    cur.execute(
        f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    root_conn.commit()
    cur.close()
    root_conn.close()

    with db_session() as conn:
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) NOT NULL UNIQUE,
                email VARCHAR(255) NOT NULL UNIQUE,
                password_hash VARCHAR(255) NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS crowd_records (
                id INT AUTO_INCREMENT PRIMARY KEY,
                coach_id VARCHAR(32) NOT NULL,
                passenger_count INT NOT NULL,
                capacity INT NOT NULL,
                occupancy DOUBLE NOT NULL,
                crowd_status VARCHAR(32) NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_crowd_coach_id (coach_id, id DESC)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS stations (
                station_id VARCHAR(32) PRIMARY KEY,
                station_name VARCHAR(150) NOT NULL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS routes (
                route_id VARCHAR(32) PRIMARY KEY,
                route_name VARCHAR(150) NOT NULL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS trains (
                train_id VARCHAR(32) PRIMARY KEY,
                route_id VARCHAR(32) NOT NULL,
                current_station VARCHAR(32),
                train_status VARCHAR(32) DEFAULT 'IDLE',
                FOREIGN KEY (route_id) REFERENCES routes(route_id),
                FOREIGN KEY (current_station) REFERENCES stations(station_id)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS coaches (
                coach_id VARCHAR(32) PRIMARY KEY,
                train_id VARCHAR(32) NOT NULL,
                capacity INT NOT NULL,
                position INT NOT NULL,
                FOREIGN KEY (train_id) REFERENCES trains(train_id)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS cameras (
                camera_id VARCHAR(32) PRIMARY KEY,
                coach_id VARCHAR(32) NOT NULL,
                camera_type VARCHAR(64),
                FOREIGN KEY (coach_id) REFERENCES coaches(coach_id)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS station_events (
                id INT AUTO_INCREMENT PRIMARY KEY,
                train_id VARCHAR(32) NOT NULL,
                station_id VARCHAR(32) NOT NULL,
                event_type VARCHAR(64) NOT NULL,
                boarded INT DEFAULT 0,
                alighted INT DEFAULT 0,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (train_id) REFERENCES trains(train_id),
                FOREIGN KEY (station_id) REFERENCES stations(station_id)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS route_stations (
                route_id VARCHAR(32) NOT NULL,
                station_id VARCHAR(32) NOT NULL,
                station_order INT NOT NULL,
                PRIMARY KEY (route_id, station_id),
                UNIQUE (route_id, station_order),
                FOREIGN KEY (route_id) REFERENCES routes(route_id),
                FOREIGN KEY (station_id) REFERENCES stations(station_id)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS simulated_occupancy (
                coach_id VARCHAR(32) PRIMARY KEY,
                passenger_count INT NOT NULL DEFAULT 0,
                capacity INT NOT NULL,
                occupancy DOUBLE NOT NULL DEFAULT 0,
                crowd_status VARCHAR(32) NOT NULL DEFAULT 'LOW',
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INT AUTO_INCREMENT PRIMARY KEY,
                coach_id VARCHAR(32) NOT NULL,
                alert_type VARCHAR(64) NOT NULL,
                message VARCHAR(255) NOT NULL,
                occupancy DOUBLE NOT NULL,
                status VARCHAR(32) DEFAULT 'ACTIVE',
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (coach_id) REFERENCES coaches(coach_id)
            )
        """)
        c.close()
