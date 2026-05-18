from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

from travel_recommendation_system.time_utils import beijing_now


db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    nickname = db.Column(db.String(80), nullable=False)
    gender = db.Column(db.String(20), default="")
    phone = db.Column(db.String(30), nullable=True, default="")
    email = db.Column(db.String(120), nullable=True, default="")
    role = db.Column(db.String(20), default="user", nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=beijing_now, nullable=False)

    comments = db.relationship("Comment", back_populates="user", cascade="all, delete-orphan")
    ratings = db.relationship("Rating", back_populates="user", cascade="all, delete-orphan")
    favorites = db.relationship("Favorite", back_populates="user", cascade="all, delete-orphan")
    histories = db.relationship("BrowseHistory", back_populates="user", cascade="all, delete-orphan")
    logs = db.relationship("SystemLog", back_populates="user")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return self.role == "admin"


class ScenicSpot(db.Model):
    __tablename__ = "scenic_spots"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    region = db.Column(db.String(80), nullable=False, index=True)
    city = db.Column(db.String(80), default="", index=True)
    address = db.Column(db.String(500), default="")
    category = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    image_url = db.Column(db.String(500), default="")
    ticket_price = db.Column(db.Numeric(10, 2), default=0)
    ticket_info = db.Column(db.String(255), default="")
    opening_hours = db.Column(db.String(120), default="")
    source_url = db.Column(db.String(500), default="")
    source_rating = db.Column(db.Float, nullable=True)
    views = db.Column(db.Integer, nullable=True, index=True)
    longitude = db.Column(db.Float, nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    amap_location_status = db.Column(db.String(50), nullable=True)
    amap_updated_at = db.Column(db.DateTime, nullable=True)
    suggested_duration = db.Column(db.String(120), default="")
    suggested_season = db.Column(db.String(120), default="")
    tips = db.Column(db.Text, default="")
    data_source = db.Column(db.String(80), default="")
    created_at = db.Column(db.DateTime, default=beijing_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=beijing_now, onupdate=beijing_now, nullable=False)

    comments = db.relationship("Comment", back_populates="spot", cascade="all, delete-orphan")
    ratings = db.relationship("Rating", back_populates="spot", cascade="all, delete-orphan")
    favorites = db.relationship("Favorite", back_populates="spot", cascade="all, delete-orphan")
    histories = db.relationship("BrowseHistory", back_populates="spot", cascade="all, delete-orphan")


class Comment(db.Model):
    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    spot_id = db.Column(db.Integer, db.ForeignKey("scenic_spots.id"), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=beijing_now, nullable=False)

    user = db.relationship("User", back_populates="comments")
    spot = db.relationship("ScenicSpot", back_populates="comments")


class Rating(db.Model):
    __tablename__ = "ratings"
    __table_args__ = (db.UniqueConstraint("user_id", "spot_id", name="uq_rating_user_spot"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    spot_id = db.Column(db.Integer, db.ForeignKey("scenic_spots.id"), nullable=False, index=True)
    score = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=beijing_now, nullable=False)

    user = db.relationship("User", back_populates="ratings")
    spot = db.relationship("ScenicSpot", back_populates="ratings")


class Favorite(db.Model):
    __tablename__ = "favorites"
    __table_args__ = (db.UniqueConstraint("user_id", "spot_id", name="uq_favorite_user_spot"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    spot_id = db.Column(db.Integer, db.ForeignKey("scenic_spots.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=beijing_now, nullable=False)

    user = db.relationship("User", back_populates="favorites")
    spot = db.relationship("ScenicSpot", back_populates="favorites")


class BrowseHistory(db.Model):
    __tablename__ = "browse_history"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    spot_id = db.Column(db.Integer, db.ForeignKey("scenic_spots.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=beijing_now, nullable=False)

    user = db.relationship("User", back_populates="histories")
    spot = db.relationship("ScenicSpot", back_populates="histories")


class SystemLog(db.Model):
    __tablename__ = "system_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = db.Column(db.String(100), nullable=False, index=True)
    detail = db.Column(db.String(500), default="")
    ip_address = db.Column(db.String(50), default="")
    created_at = db.Column(db.DateTime, default=beijing_now, nullable=False)

    user = db.relationship("User", back_populates="logs")
