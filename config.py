import os
from urllib.parse import quote_plus

from dotenv import load_dotenv


load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "travel-recommendation-dev-secret")

    AMAP_JS_KEY = os.getenv("AMAP_JS_KEY", "").strip()
    AMAP_SECURITY_CODE = os.getenv("AMAP_SECURITY_CODE", "").strip()
    AMAP_WEB_SERVICE_KEY = os.getenv("AMAP_WEB_SERVICE_KEY", "").strip()

    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "root")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "travel_recommendation")

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://{}:{}@{}:{}/{}?charset=utf8mb4".format(
            MYSQL_USER,
            quote_plus(MYSQL_PASSWORD),
            MYSQL_HOST,
            MYSQL_PORT,
            MYSQL_DATABASE,
        ),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }
