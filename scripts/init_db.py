import sys
from pathlib import Path

import pymysql
from pymysql.err import OperationalError
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import app, ensure_views_ready
from config import Config
from travel_recommendation_system.models import ScenicSpot, User, db


SCENIC_SPOT_MIGRATION_COLUMNS = [
    ("city", "city VARCHAR(80) DEFAULT ''", "region"),
    ("address", "address VARCHAR(500) DEFAULT ''", "city"),
    ("ticket_info", "ticket_info VARCHAR(255) DEFAULT ''", "ticket_price"),
    ("source_url", "source_url VARCHAR(500) DEFAULT ''", "opening_hours"),
    ("source_rating", "source_rating FLOAT NULL", "source_url"),
    ("views", "views INT NULL", "source_rating"),
    ("longitude", "longitude FLOAT NULL", "source_rating"),
    ("latitude", "latitude FLOAT NULL", "longitude"),
    ("amap_location_status", "amap_location_status VARCHAR(50) NULL", "latitude"),
    ("amap_updated_at", "amap_updated_at DATETIME NULL", "amap_location_status"),
    ("suggested_duration", "suggested_duration VARCHAR(120) DEFAULT ''", "amap_updated_at"),
    ("suggested_season", "suggested_season VARCHAR(120) DEFAULT ''", "suggested_duration"),
    ("tips", "tips TEXT", "suggested_season"),
    ("data_source", "data_source VARCHAR(80) DEFAULT ''", "tips"),
]

USER_MIGRATION_COLUMNS = [
    ("phone", "phone VARCHAR(30) NULL DEFAULT ''", "gender"),
    ("email", "email VARCHAR(120) NULL DEFAULT ''", "phone"),
]


def ensure_database_exists():
    try:
        connection = pymysql.connect(
            host=Config.MYSQL_HOST,
            port=Config.MYSQL_PORT,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            charset="utf8mb4",
        )
    except OperationalError as exc:
        raise RuntimeError(
            "无法连接 MySQL。请确认 MySQL 已安装并启动，且 .env 中的 "
            f"MYSQL_HOST={Config.MYSQL_HOST}, MYSQL_PORT={Config.MYSQL_PORT}, "
            f"MYSQL_USER={Config.MYSQL_USER} 配置正确。原始错误：{exc}"
        ) from exc
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "CREATE DATABASE IF NOT EXISTS `{}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci".format(
                    Config.MYSQL_DATABASE
                )
            )
        connection.commit()
    finally:
        connection.close()


def build_add_column_sql(column_definition, after_column, existing_columns):
    dialect_name = db.engine.dialect.name
    suffix = ""
    if dialect_name in {"mysql", "mariadb"} and after_column in existing_columns:
        suffix = f" AFTER {after_column}"
    return f"ALTER TABLE {ScenicSpot.__tablename__} ADD COLUMN {column_definition}{suffix}"


def build_user_add_column_sql(column_definition, after_column, existing_columns):
    dialect_name = db.engine.dialect.name
    suffix = ""
    if dialect_name in {"mysql", "mariadb"} and after_column in existing_columns:
        suffix = f" AFTER {after_column}"
    return f"ALTER TABLE {User.__tablename__} ADD COLUMN {column_definition}{suffix}"


def migrate_existing_schema():
    inspector = inspect(db.engine)
    if not inspector.has_table(ScenicSpot.__tablename__):
        return []

    existing_columns = {
        column["name"]
        for column in inspector.get_columns(ScenicSpot.__tablename__)
    }
    added_columns = []
    for column_name, column_definition, after_column in SCENIC_SPOT_MIGRATION_COLUMNS:
        if column_name in existing_columns:
            continue
        statement = build_add_column_sql(column_definition, after_column, existing_columns)
        db.session.execute(text(statement))
        existing_columns.add(column_name)
        added_columns.append(column_name)

    if added_columns:
        db.session.commit()
    return added_columns


def migrate_user_schema():
    inspector = inspect(db.engine)
    if not inspector.has_table(User.__tablename__):
        return []

    columns = {
        column["name"]: column
        for column in inspector.get_columns(User.__tablename__)
    }
    existing_columns = set(columns)
    changed_columns = []

    for column_name, column_definition, after_column in USER_MIGRATION_COLUMNS:
        if column_name not in existing_columns:
            statement = build_user_add_column_sql(column_definition, after_column, existing_columns)
            db.session.execute(text(statement))
            existing_columns.add(column_name)
            changed_columns.append(column_name)
            continue

        if columns[column_name].get("nullable") is False and db.engine.dialect.name in {"mysql", "mariadb"}:
            statement = f"ALTER TABLE {User.__tablename__} MODIFY COLUMN {column_definition}"
            db.session.execute(text(statement))
            changed_columns.append(column_name)

    if changed_columns:
        db.session.commit()
    return changed_columns


def init_database():
    ensure_database_exists()
    with app.app_context():
        db.create_all()
        try:
            added_columns = migrate_existing_schema()
            changed_user_columns = migrate_user_schema()
            ensure_views_ready(force=True)
        except SQLAlchemyError:
            db.session.rollback()
            raise
    if added_columns:
        print("已补充 scenic_spots 缺失字段：{}".format("、".join(added_columns)))
    if changed_user_columns:
        print("已更新 users 字段：{}".format("、".join(changed_user_columns)))
    print("数据库和数据表初始化完成。")


if __name__ == "__main__":
    try:
        init_database()
    except RuntimeError as exc:
        print(exc)
