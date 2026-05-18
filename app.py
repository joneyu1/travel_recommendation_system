from decimal import Decimal, InvalidOperation
from functools import wraps
import random
from time import monotonic

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import and_, func, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from config import Config
from travel_recommendation_system.models import (
    BrowseHistory,
    Comment,
    Favorite,
    Rating,
    ScenicSpot,
    SystemLog,
    User,
    db,
)
from travel_recommendation_system.recommendation import (
    get_hot_recommendations,
    get_similar_spots,
    get_user_recommendations,
)
from travel_recommendation_system.services.amap_service import geocode_spot
from travel_recommendation_system.time_utils import beijing_now, format_beijing_time


app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

OPTION_CACHE_TTL = 60
ADMIN_SPOT_PER_PAGE_OPTIONS = [10, 20, 50]
ADMIN_LOG_PER_PAGE_OPTIONS = [20, 50, 100]
DETAIL_COMMENT_PER_PAGE = 5
PROFILE_RECORD_PER_PAGE = 5
USER_RECORD_LIST_PER_PAGE = 10
PROFILE_RECORD_TABS = {"favorites", "history", "comments", "ratings"}
_option_cache = {}
_views_schema_ready = False


@app.template_filter("bjtime")
def bjtime(value, fmt="%Y-%m-%d %H:%M"):
    return format_beijing_time(value, fmt)


def format_view_count(value):
    try:
        count = int(value or 0)
    except (TypeError, ValueError):
        count = 0
    if count >= 10000:
        wan_value = count / 10000
        if wan_value >= 10 or wan_value.is_integer():
            return f"{int(wan_value)}万"
        return f"{wan_value:.1f}万"
    return f"{count:,}"


@app.template_filter("view_count")
def view_count_filter(value):
    return format_view_count(value)


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


def write_log(action, detail="", user_id=None):
    try:
        log = SystemLog(
            user_id=user_id if user_id is not None else session.get("user_id"),
            action=action,
            detail=detail[:500],
            ip_address=request.headers.get("X-Forwarded-For", request.remote_addr or "")[:50],
            created_at=beijing_now(),
        )
        db.session.add(log)
        db.session.commit()
    except Exception:
        db.session.rollback()


def _cache_get(key):
    cached = _option_cache.get(key)
    if not cached:
        return None
    expires_at, value = cached
    if expires_at < monotonic():
        _option_cache.pop(key, None)
        return None
    return value


def _cache_set(key, value):
    _option_cache[key] = (monotonic() + OPTION_CACHE_TTL, value)
    return value


def clear_option_cache():
    _option_cache.clear()


def get_page_args(default_per_page, per_page_options):
    page = request.args.get("page", 1, type=int) or 1
    if page < 1:
        page = 1

    per_page = request.args.get("per_page", default_per_page, type=int) or default_per_page
    if per_page not in per_page_options:
        per_page = default_per_page
    per_page = min(per_page, 100)
    return page, per_page


def get_positive_page_arg(name, default=1):
    page = request.args.get(name, default, type=int) or default
    return max(page, 1)


def clamp_page(total, page, per_page):
    total_pages = max((total + per_page - 1) // per_page, 1)
    return min(max(page, 1), total_pages)


def escape_like_keyword(value):
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def get_distinct_categories():
    cached = _cache_get("categories")
    if cached is not None:
        return cached
    categories = [
        row[0]
        for row in db.session.query(ScenicSpot.category)
        .filter(ScenicSpot.category.isnot(None), ScenicSpot.category != "")
        .distinct()
        .order_by(ScenicSpot.category.asc())
        .all()
    ]
    return _cache_set("categories", categories)


def get_distinct_regions():
    cached = _cache_get("regions")
    if cached is not None:
        return cached
    regions = [
        row[0]
        for row in db.session.query(ScenicSpot.region)
        .filter(ScenicSpot.region.isnot(None), ScenicSpot.region != "")
        .distinct()
        .order_by(ScenicSpot.region.asc())
        .all()
    ]
    return _cache_set("regions", regions)


def get_cities_for_region(region):
    region = (region or "").strip()
    if not region:
        return []
    cache_key = f"cities:{region}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached
    cities = [
        row[0]
        for row in db.session.query(ScenicSpot.city)
        .filter(ScenicSpot.region == region, ScenicSpot.city.isnot(None), ScenicSpot.city != "")
        .distinct()
        .order_by(ScenicSpot.city.asc())
        .all()
    ]
    return _cache_set(cache_key, cities)


def average_rating_map(spot_ids=None):
    query = db.session.query(Rating.spot_id, func.avg(Rating.score), func.count(Rating.id))
    if spot_ids is not None:
        spot_ids = [spot_id for spot_id in spot_ids if spot_id]
        if not spot_ids:
            return {}
        query = query.filter(Rating.spot_id.in_(spot_ids))
    rows = query.group_by(Rating.spot_id).all()
    return {spot_id: (round(float(avg or 0), 1), int(count or 0)) for spot_id, avg, count in rows}


def random_int(min_value, max_value):
    return random.randint(min_value, max_value)


def normalize_rating_score(rating):
    try:
        score = float(rating)
    except (TypeError, ValueError):
        return None
    if not score or score <= 0:
        return None
    if score > 5:
        score = score / 2
    return min(score, 5)


def generate_views_by_rating(rating):
    score = normalize_rating_score(rating)
    if score is None:
        return random_int(100, 5000)
    if score >= 4.8:
        return random_int(50000, 120000)
    if score >= 4.5:
        return random_int(30000, 80000)
    if score >= 4.0:
        return random_int(15000, 50000)
    if score >= 3.5:
        return random_int(5000, 25000)
    return random_int(500, 10000)


def rating_for_initial_views(spot, rating_map):
    avg, count = rating_map.get(spot.id, (0, 0))
    if count:
        return avg
    return spot.source_rating


def build_add_column_sql(column_definition, after_column, existing_columns):
    dialect_name = db.engine.dialect.name
    suffix = ""
    if dialect_name in {"mysql", "mariadb"} and after_column in existing_columns:
        suffix = f" AFTER {after_column}"
    return f"ALTER TABLE {ScenicSpot.__tablename__} ADD COLUMN {column_definition}{suffix}"


def ensure_views_column():
    inspector = inspect(db.engine)
    if not inspector.has_table(ScenicSpot.__tablename__):
        return False
    existing_columns = {
        column["name"]
        for column in inspector.get_columns(ScenicSpot.__tablename__)
    }
    if "views" in existing_columns:
        return True
    statement = build_add_column_sql("views INT NULL", "source_rating", existing_columns)
    db.session.execute(text(statement))
    db.session.commit()
    return True


def initialize_missing_views():
    spots = (
        ScenicSpot.query
        .filter((ScenicSpot.views.is_(None)) | (ScenicSpot.views < 0))
        .all()
    )
    if not spots:
        return 0

    rating_map = average_rating_map([spot.id for spot in spots])
    for spot in spots:
        spot.views = generate_views_by_rating(rating_for_initial_views(spot, rating_map))
    db.session.commit()
    return len(spots)


def ensure_views_ready(force=False):
    global _views_schema_ready
    if _views_schema_ready and not force:
        return
    try:
        if ensure_views_column():
            initialize_missing_views()
            _views_schema_ready = True
    except Exception:
        db.session.rollback()
        raise


def increment_spot_views(spot_id):
    ensure_views_ready()
    updated = (
        ScenicSpot.query
        .filter(ScenicSpot.id == spot_id)
        .update({ScenicSpot.views: func.coalesce(ScenicSpot.views, 0) + 1}, synchronize_session=False)
    )
    if not updated:
        db.session.rollback()
        return None
    db.session.commit()
    return int(
        db.session.query(func.coalesce(ScenicSpot.views, 0))
        .filter(ScenicSpot.id == spot_id)
        .scalar()
        or 0
    )


@app.before_request
def prepare_views_data():
    if request.endpoint == "static":
        return
    ensure_views_ready()


def attach_rating_info(spots):
    spots = list(spots)
    rating_map = average_rating_map([spot.id for spot in spots])
    for spot in spots:
        avg, count = rating_map.get(spot.id, (0, 0))
        spot.avg_score = avg if count else (round(float(spot.source_rating), 1) if spot.source_rating else 0)
        spot.rating_count = count
        spot.views = int(spot.views or 0)
    return spots


def unique_browse_history_query(user_id):
    latest_histories = (
        db.session.query(
            BrowseHistory.spot_id,
            func.max(BrowseHistory.created_at).label("last_seen"),
        )
        .filter(BrowseHistory.user_id == user_id)
        .group_by(BrowseHistory.spot_id)
        .subquery()
    )
    return (
        BrowseHistory.query
        .join(
            latest_histories,
            and_(
                BrowseHistory.spot_id == latest_histories.c.spot_id,
                BrowseHistory.created_at == latest_histories.c.last_seen,
            ),
        )
        .filter(BrowseHistory.user_id == user_id)
        .options(joinedload(BrowseHistory.spot))
        .order_by(latest_histories.c.last_seen.desc(), BrowseHistory.id.desc())
    )


def get_unique_browse_histories(user_id, limit=None):
    query = unique_browse_history_query(user_id)
    if limit:
        query = query.limit(limit)
    return query.all()


def get_recent_browse_spots(user_id, limit=6):
    if not user_id or limit <= 0:
        return []

    latest_histories = (
        db.session.query(
            BrowseHistory.spot_id,
            func.max(BrowseHistory.created_at).label("last_seen"),
        )
        .filter(BrowseHistory.user_id == user_id)
        .group_by(BrowseHistory.spot_id)
        .subquery()
    )
    spots = (
        db.session.query(ScenicSpot)
        .join(latest_histories, ScenicSpot.id == latest_histories.c.spot_id)
        .order_by(latest_histories.c.last_seen.desc(), ScenicSpot.id.desc())
        .limit(limit)
        .all()
    )
    return attach_rating_info(spots)


def login_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("请先登录后再访问该功能。", "warning")
            next_url = request.form.get("next", "").strip() if request.method == "POST" else request.path
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = request.path
            return redirect(url_for("login", next=next_url))
        return view_func(*args, **kwargs)

    return wrapper


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            flash("请先登录管理员账号。", "warning")
            return redirect(url_for("login", next=request.path))
        if not user.is_admin:
            write_log("拒绝访问后台", "普通用户尝试访问管理员后台", user.id)
            flash("当前账号没有后台管理权限。", "danger")
            return redirect(url_for("index"))
        return view_func(*args, **kwargs)

    return wrapper


@app.context_processor
def inject_global_data():
    user = get_current_user()
    try:
        categories = get_distinct_categories()
        regions = get_distinct_regions()
        favorite_ids = set()
        if user:
            favorite_ids = {
                row[0]
                for row in db.session.query(Favorite.spot_id).filter_by(user_id=user.id).all()
            }
    except Exception:
        db.session.rollback()
        categories = []
        regions = []
        favorite_ids = set()
    return {
        "current_user": user,
        "nav_categories": categories,
        "nav_regions": regions,
        "nav_cities": [],
        "current_favorite_ids": favorite_ids,
    }


@app.route("/")
def index():
    user = get_current_user()
    carousel_spots = get_hot_recommendations(5)
    fallback_spots = get_hot_recommendations(6)
    recent_spots = []
    recent_spots_notice = ""
    if user:
        recent_spots = get_recent_browse_spots(user.id, 6)
        if not recent_spots:
            recent_spots = fallback_spots
            recent_spots_notice = "暂无浏览记录，为你推荐热门景点"
    else:
        recent_spots = fallback_spots
        recent_spots_notice = "登录后可查看你的最近浏览记录"

    personalized_spots = []
    if user:
        personalized_spots = attach_rating_info(get_user_recommendations(user.id, 6))

    category_entries = (
        db.session.query(ScenicSpot.category, func.count(ScenicSpot.id))
        .group_by(ScenicSpot.category)
        .order_by(func.count(ScenicSpot.id).desc())
        .all()
    )
    return render_template(
        "index.html",
        carousel_spots=carousel_spots,
        recent_spots=recent_spots,
        recent_spots_notice=recent_spots_notice,
        personalized_spots=personalized_spots,
        category_entries=category_entries,
    )


@app.route("/api/check-username")
def api_check_username():
    username = request.args.get("username", "").strip()
    exists = bool(username and User.query.filter_by(username=username).first())
    return jsonify({"exists": exists})


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        nickname = request.form.get("nickname", "").strip()

        if not username or not password or not confirm_password or not nickname:
            flash("用户名、密码、确认密码和昵称不能为空。", "warning")
            return render_template("register.html", form_data=request.form)
        if password != confirm_password:
            flash("两次输入的密码不一致。", "warning")
            return render_template("register.html", form_data=request.form)
        if User.query.filter_by(username=username).first():
            username_error = "该用户名已存在，请返回登录"
            flash(username_error, "warning")
            return render_template("register.html", form_data=request.form, username_error=username_error)

        user = User(username=username, nickname=nickname, role="user")
        user.set_password(password)
        try:
            db.session.add(user)
            db.session.commit()
            write_log("用户注册", f"新用户注册：{username}", user.id)
            flash("注册成功，请登录。", "success")
            return redirect(url_for("login"))
        except IntegrityError:
            db.session.rollback()
            username_error = "该用户名已存在，请返回登录"
            flash(username_error, "warning")
            return render_template("register.html", form_data=request.form, username_error=username_error)
        except Exception:
            db.session.rollback()
            flash("注册失败，请稍后重试。", "danger")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()

        if not username or not password:
            flash("用户名和密码不能为空。", "warning")
            return render_template("login.html")
        if not user or not user.check_password(password):
            flash("用户名或密码错误。", "danger")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user.id
        session["username"] = user.username
        session["role"] = user.role
        write_log("用户登录", f"{user.username} 登录系统", user.id)
        flash("登录成功。", "success")

        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("admin_dashboard" if user.is_admin else "index"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    user = get_current_user()
    if user:
        write_log("用户退出", f"{user.username} 退出系统", user.id)
    session.clear()
    flash("已退出登录。", "info")
    return redirect(url_for("index"))


@app.route("/spots")
def spots():
    keyword = request.args.get("keyword", "").strip()
    match_mode = request.args.get("match_mode", "strict").strip()
    if match_mode not in {"strict", "fuzzy"}:
        match_mode = "strict"
    region = request.args.get("region", "").strip()
    city = request.args.get("city", "").strip()
    category = request.args.get("category", "").strip()
    page = request.args.get("page", 1, type=int) or 1
    per_page = request.args.get("per_page", 12, type=int) or 12
    per_page_options = [12, 24, 36]
    if per_page not in per_page_options:
        per_page = 12
    page = max(page, 1)

    if region and city:
        city_belongs_to_region = (
            db.session.query(ScenicSpot.id)
            .filter(ScenicSpot.region == region, ScenicSpot.city == city)
            .first()
        )
        if not city_belongs_to_region:
            city = ""

    views_expr = func.coalesce(ScenicSpot.views, 0)
    query = ScenicSpot.query
    if keyword:
        normalized_keyword = escape_like_keyword(keyword.lower())
        name_expr = func.lower(ScenicSpot.name)
        if match_mode == "strict":
            query = query.filter(name_expr.like(f"{normalized_keyword}%", escape="\\"))
        else:
            query = query.filter(name_expr.like(f"%{normalized_keyword}%", escape="\\"))
    if region:
        query = query.filter(ScenicSpot.region == region)
    if city:
        query = query.filter(ScenicSpot.city == city)
    if category:
        query = query.filter(ScenicSpot.category == category)

    query = query.order_by(views_expr.desc(), ScenicSpot.id.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    if pagination.pages and page > pagination.pages:
        return redirect(
            url_for(
                "spots",
                keyword=keyword,
                match_mode=match_mode,
                region=region,
                city=city,
                category=category,
                page=pagination.pages,
                per_page=per_page,
            )
        )

    scenic_spots = attach_rating_info(pagination.items)
    result_start = (pagination.page - 1) * pagination.per_page + 1 if pagination.total else 0
    result_end = min(pagination.page * pagination.per_page, pagination.total)

    regions = get_distinct_regions()
    cities = get_cities_for_region(region)
    categories = get_distinct_categories()
    return render_template(
        "spots.html",
        spots=scenic_spots,
        pagination=pagination,
        keyword=keyword,
        match_mode=match_mode,
        selected_region=region,
        selected_city=city,
        selected_category=category,
        regions=regions,
        cities=cities,
        categories=categories,
        per_page=per_page,
        per_page_options=per_page_options,
        result_start=result_start,
        result_end=result_end,
    )


@app.route("/api/cities")
def api_cities():
    region = request.args.get("region", "").strip()
    if not region:
        return jsonify([])
    return jsonify(get_cities_for_region(region))


@app.route("/api/scenic-spots/views")
def api_scenic_spot_views():
    rows = db.session.query(ScenicSpot.id, func.coalesce(ScenicSpot.views, 0)).all()
    return jsonify(
        {
            "views": [
                {
                    "id": spot_id,
                    "views": int(views or 0),
                    "views_label": format_view_count(views),
                }
                for spot_id, views in rows
            ]
        }
    )


@app.route("/api/scenic-spots/<int:spot_id>/view", methods=["POST"])
def api_increment_scenic_spot_view(spot_id):
    if not db.session.get(ScenicSpot, spot_id):
        return jsonify({"error": "spot not found"}), 404
    views = increment_spot_views(spot_id)
    if views is None:
        return jsonify({"error": "spot not found"}), 404
    return jsonify({"id": spot_id, "views": views, "views_label": format_view_count(views)})


@app.route("/spot/<int:spot_id>")
@app.route("/spots/<int:spot_id>")
def spot_detail(spot_id):
    spot = ScenicSpot.query.get_or_404(spot_id)
    comment_page = get_positive_page_arg("comment_page")
    updated_views = increment_spot_views(spot.id)
    if updated_views is not None:
        spot.views = updated_views
    user = get_current_user()
    if user:
        try:
            histories = (
                BrowseHistory.query.filter_by(user_id=user.id, spot_id=spot.id)
                .order_by(BrowseHistory.created_at.desc())
                .all()
            )
            if histories:
                histories[0].created_at = beijing_now()
                for duplicate in histories[1:]:
                    db.session.delete(duplicate)
            else:
                db.session.add(BrowseHistory(user_id=user.id, spot_id=spot.id, created_at=beijing_now()))
            db.session.commit()
            write_log("浏览景点", f"浏览景点：{spot.name}", user.id)
        except Exception:
            db.session.rollback()

    if (spot.longitude is None or spot.latitude is None) and any(
        [spot.address, spot.city, spot.region, spot.name]
    ):
        geocode_spot(spot)

    avg, count = average_rating_map([spot.id]).get(spot.id, (0, 0))
    if not count and spot.source_rating:
        avg = round(float(spot.source_rating), 1)
    is_favorited = False
    user_rating = None
    if user:
        is_favorited = Favorite.query.filter_by(user_id=user.id, spot_id=spot.id).first() is not None
        user_rating = Rating.query.filter_by(user_id=user.id, spot_id=spot.id).first()

    comments_query = (
        Comment.query
        .filter_by(spot_id=spot.id)
        .options(joinedload(Comment.user))
        .order_by(Comment.created_at.desc(), Comment.id.desc())
    )
    comments_pagination = comments_query.paginate(
        page=comment_page,
        per_page=DETAIL_COMMENT_PER_PAGE,
        error_out=False,
    )
    if comment_page != 1 and (not comments_pagination.pages or comment_page > comments_pagination.pages):
        return redirect(
            url_for(
                "spot_detail",
                spot_id=spot.id,
                comment_page=comments_pagination.pages or 1,
                _anchor="spot-comments",
            )
        )
    similar_spots = attach_rating_info(get_similar_spots(spot.id, 6))
    favorite_count = Favorite.query.filter_by(spot_id=spot.id).count()
    browse_count = int(spot.views or 0)
    return render_template(
        "spot_detail.html",
        spot=spot,
        avg_score=avg,
        rating_count=count,
        favorite_count=favorite_count,
        browse_count=browse_count,
        comment_count=comments_pagination.total,
        is_favorited=is_favorited,
        user_rating=user_rating,
        comments=comments_pagination.items,
        comments_pagination=comments_pagination,
        comment_per_page=DETAIL_COMMENT_PER_PAGE,
        similar_spots=similar_spots,
        amap_js_key=app.config.get("AMAP_JS_KEY", ""),
        amap_security_code=app.config.get("AMAP_SECURITY_CODE", ""),
    )


@app.route("/spot/<int:spot_id>/favorite", methods=["POST"])
@login_required
def toggle_favorite(spot_id):
    spot = ScenicSpot.query.get_or_404(spot_id)
    user_id = session["user_id"]
    favorite = Favorite.query.filter_by(user_id=user_id, spot_id=spot_id).first()
    next_url = request.form.get("next", "").strip()
    try:
        if favorite:
            db.session.delete(favorite)
            db.session.commit()
            write_log("取消收藏", f"取消收藏景点：{spot.name}", user_id)
            flash("已取消收藏。", "info")
        else:
            db.session.add(Favorite(user_id=user_id, spot_id=spot_id))
            db.session.commit()
            write_log("收藏景点", f"收藏景点：{spot.name}", user_id)
            flash("收藏成功。", "success")
    except Exception:
        db.session.rollback()
        flash("收藏操作失败，请稍后重试。", "danger")
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("spot_detail", spot_id=spot_id))


@app.route("/spot/<int:spot_id>/comment", methods=["POST"])
@login_required
def add_comment(spot_id):
    spot = ScenicSpot.query.get_or_404(spot_id)
    content = request.form.get("content", "").strip()
    if not content:
        flash("评论内容不能为空。", "warning")
        return redirect(url_for("spot_detail", spot_id=spot_id))

    try:
        db.session.add(Comment(user_id=session["user_id"], spot_id=spot_id, content=content))
        db.session.commit()
        write_log("发表评论", f"评论景点：{spot.name}", session["user_id"])
        flash("评论发布成功。", "success")
    except Exception:
        db.session.rollback()
        flash("评论发布失败，请稍后重试。", "danger")
    return redirect(url_for("spot_detail", spot_id=spot_id, _anchor="spot-comments"))


@app.route("/spot/<int:spot_id>/rate", methods=["POST"])
@login_required
def rate_spot(spot_id):
    spot = ScenicSpot.query.get_or_404(spot_id)
    try:
        score = int(request.form.get("score", "0"))
    except ValueError:
        score = 0
    if score < 1 or score > 5:
        flash("评分范围必须在 1 到 5 分之间。", "warning")
        return redirect(url_for("spot_detail", spot_id=spot_id))

    try:
        rating = Rating.query.filter_by(user_id=session["user_id"], spot_id=spot_id).first()
        if rating:
            rating.score = score
            rating.created_at = beijing_now()
        else:
            rating = Rating(user_id=session["user_id"], spot_id=spot_id, score=score, created_at=beijing_now())
            db.session.add(rating)
        db.session.commit()
        write_log("景点评分", f"为景点 {spot.name} 评分：{score}", session["user_id"])
        flash("评分保存成功。", "success")
    except Exception:
        db.session.rollback()
        flash("评分保存失败，请稍后重试。", "danger")
    return redirect(url_for("spot_detail", spot_id=spot_id))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = get_current_user()
    if request.method == "POST":
        nickname = request.form.get("nickname", "").strip()
        if not nickname:
            flash("昵称不能为空。", "warning")
            return redirect(url_for("profile"))
        user.nickname = nickname
        user.gender = request.form.get("gender", "").strip()
        user.phone = request.form.get("phone", "").strip()
        user.email = request.form.get("email", "").strip()
        try:
            db.session.commit()
            write_log("修改个人信息", "用户修改个人中心资料", user.id)
            flash("个人信息已更新。", "success")
        except Exception:
            db.session.rollback()
            flash("个人信息更新失败，请稍后重试。", "danger")
        return redirect(url_for("profile"))

    active_tab = request.args.get("tab", "favorites")
    if active_tab not in PROFILE_RECORD_TABS:
        active_tab = "favorites"

    fav_page = get_positive_page_arg("fav_page")
    history_page = get_positive_page_arg("history_page")
    profile_comment_page = get_positive_page_arg("profile_comment_page")
    rating_page = get_positive_page_arg("rating_page")

    favorites_query = (
        Favorite.query
        .filter_by(user_id=user.id)
        .options(joinedload(Favorite.spot))
        .order_by(Favorite.created_at.desc(), Favorite.id.desc())
    )
    histories_query = unique_browse_history_query(user.id)
    comments_query = (
        Comment.query
        .filter_by(user_id=user.id)
        .options(joinedload(Comment.spot))
        .order_by(Comment.created_at.desc(), Comment.id.desc())
    )
    ratings_query = (
        Rating.query
        .filter_by(user_id=user.id)
        .options(joinedload(Rating.spot))
        .order_by(Rating.created_at.desc(), Rating.id.desc())
    )

    favorites_pagination = favorites_query.paginate(page=fav_page, per_page=PROFILE_RECORD_PER_PAGE, error_out=False)
    histories_pagination = histories_query.paginate(page=history_page, per_page=PROFILE_RECORD_PER_PAGE, error_out=False)
    comments_pagination = comments_query.paginate(
        page=profile_comment_page,
        per_page=PROFILE_RECORD_PER_PAGE,
        error_out=False,
    )
    ratings_pagination = ratings_query.paginate(page=rating_page, per_page=PROFILE_RECORD_PER_PAGE, error_out=False)

    clamped_pages = {
        "fav_page": clamp_page(favorites_pagination.total, fav_page, PROFILE_RECORD_PER_PAGE),
        "history_page": clamp_page(histories_pagination.total, history_page, PROFILE_RECORD_PER_PAGE),
        "profile_comment_page": clamp_page(comments_pagination.total, profile_comment_page, PROFILE_RECORD_PER_PAGE),
        "rating_page": clamp_page(ratings_pagination.total, rating_page, PROFILE_RECORD_PER_PAGE),
    }
    if (
        clamped_pages["fav_page"] != fav_page
        or clamped_pages["history_page"] != history_page
        or clamped_pages["profile_comment_page"] != profile_comment_page
        or clamped_pages["rating_page"] != rating_page
    ):
        return redirect(url_for("profile", tab=active_tab, _anchor="profile-records", **clamped_pages))

    return render_template(
        "profile.html",
        user=user,
        favorites=favorites_pagination.items,
        histories=histories_pagination.items,
        comments=comments_pagination.items,
        ratings=ratings_pagination.items,
        favorites_pagination=favorites_pagination,
        histories_pagination=histories_pagination,
        profile_comments_pagination=comments_pagination,
        ratings_pagination=ratings_pagination,
        fav_page=favorites_pagination.page,
        history_page=histories_pagination.page,
        profile_comment_page=comments_pagination.page,
        rating_page=ratings_pagination.page,
        active_profile_tab=active_tab,
        profile_record_per_page=PROFILE_RECORD_PER_PAGE,
    )


@app.route("/favorites")
@login_required
def favorites():
    page = get_positive_page_arg("page")
    favorites_query = (
        Favorite.query
        .filter_by(user_id=session["user_id"])
        .options(joinedload(Favorite.spot))
        .order_by(Favorite.created_at.desc(), Favorite.id.desc())
    )
    pagination = favorites_query.paginate(page=page, per_page=USER_RECORD_LIST_PER_PAGE, error_out=False)
    if page != 1 and (not pagination.pages or page > pagination.pages):
        return redirect(url_for("favorites", page=pagination.pages or 1))
    return render_template("favorites.html", favorites=pagination.items, pagination=pagination)


@app.route("/history")
@login_required
def history():
    page = get_positive_page_arg("page")
    pagination = unique_browse_history_query(session["user_id"]).paginate(
        page=page,
        per_page=USER_RECORD_LIST_PER_PAGE,
        error_out=False,
    )
    if page != 1 and (not pagination.pages or page > pagination.pages):
        return redirect(url_for("history", page=pagination.pages or 1))
    return render_template("history.html", histories=pagination.items, pagination=pagination)


@app.route("/admin")
@admin_required
def admin_dashboard():
    def count_non_empty_distinct(column):
        return (
            db.session.query(func.count(func.distinct(func.trim(column))))
            .filter(column.isnot(None), func.trim(column) != "")
            .scalar()
            or 0
        )

    valid_favorites = (
        db.session.query(Favorite.user_id, Favorite.spot_id)
        .join(User, Favorite.user_id == User.id)
        .join(ScenicSpot, Favorite.spot_id == ScenicSpot.id)
        .group_by(Favorite.user_id, Favorite.spot_id)
        .subquery()
    )
    stats = {
        "users": User.query.count(),
        "spots": ScenicSpot.query.count(),
        "comments": Comment.query.count(),
        "favorites": db.session.query(func.count()).select_from(valid_favorites).scalar() or 0,
        "histories": BrowseHistory.query.count(),
        "ratings": Rating.query.count(),
        "cities": count_non_empty_distinct(ScenicSpot.city),
        "regions": count_non_empty_distinct(ScenicSpot.region),
        "data_sources": count_non_empty_distinct(ScenicSpot.data_source),
    }
    hot_spots = attach_rating_info(get_hot_recommendations(10))
    behavior_stats = (
        db.session.query(SystemLog.action, func.count(SystemLog.id))
        .group_by(SystemLog.action)
        .order_by(func.count(SystemLog.id).desc())
        .limit(10)
        .all()
    )
    region_stats = (
        db.session.query(ScenicSpot.region, func.count(ScenicSpot.id))
        .group_by(ScenicSpot.region)
        .order_by(func.count(ScenicSpot.id).desc())
        .all()
    )
    category_stats = (
        db.session.query(ScenicSpot.category, func.count(ScenicSpot.id))
        .group_by(ScenicSpot.category)
        .order_by(func.count(ScenicSpot.id).desc())
        .all()
    )
    source_stats = (
        db.session.query(ScenicSpot.data_source, func.count(ScenicSpot.id))
        .filter(ScenicSpot.data_source != "")
        .group_by(ScenicSpot.data_source)
        .order_by(func.count(ScenicSpot.id).desc())
        .all()
    )
    ticket_stats = {
        "free_text": ScenicSpot.query.filter(ScenicSpot.ticket_info.like("%免费%")).count(),
        "paid_price": ScenicSpot.query.filter(ScenicSpot.ticket_price > 0).count(),
        "zero_or_unknown": ScenicSpot.query.filter(ScenicSpot.ticket_price == 0, ScenicSpot.ticket_info == "").count(),
    }
    recent_logs = SystemLog.query.order_by(SystemLog.created_at.desc()).limit(8).all()
    max_region_count = max([count for _, count in region_stats], default=1)
    max_category_count = max([count for _, count in category_stats], default=1)

    def build_chart_data(entries, empty_name):
        return [
            {"name": name or empty_name, "count": int(count or 0)}
            for name, count in entries[:10]
        ]

    hot_chart_data = [
        {
            "name": spot.name,
            "count": float(spot.hot_score or 0),
            "rank": index,
            "region": spot.region or "未标注地区",
            "category": spot.category or "未标注类别",
            "rating": float(spot.avg_score or 0),
            "hot_score": float(spot.hot_score or 0),
        }
        for index, spot in enumerate(hot_spots, start=1)
    ]
    region_chart_data = build_chart_data(region_stats, "未标注地区")
    category_chart_data = build_chart_data(category_stats, "未标注类别")

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        hot_chart_data=hot_chart_data,
        behavior_stats=behavior_stats,
        region_stats=region_stats,
        category_stats=category_stats,
        region_chart_data=region_chart_data,
        category_chart_data=category_chart_data,
        source_stats=source_stats,
        ticket_stats=ticket_stats,
        recent_logs=recent_logs,
        max_region_count=max_region_count,
        max_category_count=max_category_count,
    )


@app.route("/admin/spots")
@admin_required
def admin_spots():
    page, per_page = get_page_args(10, ADMIN_SPOT_PER_PAGE_OPTIONS)
    pagination = ScenicSpot.query.order_by(ScenicSpot.created_at.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )
    if pagination.pages and page > pagination.pages:
        return redirect(url_for("admin_spots", page=pagination.pages, per_page=per_page))
    result_start = (pagination.page - 1) * pagination.per_page + 1 if pagination.total else 0
    result_end = min(pagination.page * pagination.per_page, pagination.total)
    return render_template(
        "admin/spots.html",
        spots=pagination.items,
        pagination=pagination,
        per_page=per_page,
        per_page_options=ADMIN_SPOT_PER_PAGE_OPTIONS,
        result_start=result_start,
        result_end=result_end,
    )


def _read_spot_form():
    try:
        ticket_price = Decimal(request.form.get("ticket_price", "0") or "0")
    except InvalidOperation:
        ticket_price = Decimal("0")
    try:
        source_rating_value = request.form.get("source_rating", "").strip()
        source_rating = float(source_rating_value) if source_rating_value else None
    except ValueError:
        source_rating = None
    return {
        "name": request.form.get("name", "").strip(),
        "region": request.form.get("region", "").strip(),
        "city": request.form.get("city", "").strip(),
        "address": request.form.get("address", "").strip(),
        "category": request.form.get("category", "").strip(),
        "description": request.form.get("description", "").strip(),
        "image_url": request.form.get("image_url", "").strip(),
        "ticket_price": ticket_price,
        "ticket_info": request.form.get("ticket_info", "").strip(),
        "opening_hours": request.form.get("opening_hours", "").strip(),
        "source_url": request.form.get("source_url", "").strip(),
        "source_rating": source_rating,
        "suggested_duration": request.form.get("suggested_duration", "").strip(),
        "suggested_season": request.form.get("suggested_season", "").strip(),
        "tips": request.form.get("tips", "").strip(),
        "data_source": request.form.get("data_source", "").strip(),
    }


def _validate_spot_data(data):
    required_fields = ["name", "region", "category", "description"]
    return all(data.get(field) for field in required_fields)


@app.route("/admin/spots/new", methods=["GET", "POST"])
@admin_required
def admin_spot_new():
    if request.method == "POST":
        data = _read_spot_form()
        if not _validate_spot_data(data):
            flash("名称、地区、类别和简介不能为空。", "warning")
            return render_template("admin/spot_form.html", spot=None)
        try:
            spot = ScenicSpot(**data)
            spot.views = generate_views_by_rating(spot.source_rating)
            db.session.add(spot)
            db.session.commit()
            clear_option_cache()
            write_log("新增景点", f"新增景点：{spot.name}")
            flash("景点新增成功。", "success")
            return redirect(url_for("admin_spots"))
        except Exception:
            db.session.rollback()
            flash("景点新增失败，请检查表单后重试。", "danger")
    return render_template("admin/spot_form.html", spot=None)


@app.route("/admin/spots/<int:spot_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_spot_edit(spot_id):
    spot = ScenicSpot.query.get_or_404(spot_id)
    page, per_page = get_page_args(10, ADMIN_SPOT_PER_PAGE_OPTIONS)
    if request.method == "POST":
        data = _read_spot_form()
        if not _validate_spot_data(data):
            flash("名称、地区、类别和简介不能为空。", "warning")
            return render_template("admin/spot_form.html", spot=spot, return_page=page, return_per_page=per_page)
        try:
            for key, value in data.items():
                setattr(spot, key, value)
            db.session.commit()
            clear_option_cache()
            write_log("修改景点", f"修改景点：{spot.name}")
            flash("景点信息已更新。", "success")
            return redirect(url_for("admin_spots", page=page, per_page=per_page))
        except Exception:
            db.session.rollback()
            flash("景点更新失败，请稍后重试。", "danger")
    return render_template("admin/spot_form.html", spot=spot, return_page=page, return_per_page=per_page)


@app.route("/admin/spots/<int:spot_id>/delete", methods=["POST"])
@admin_required
def admin_spot_delete(spot_id):
    page, per_page = get_page_args(10, ADMIN_SPOT_PER_PAGE_OPTIONS)
    spot = ScenicSpot.query.get_or_404(spot_id)
    try:
        name = spot.name
        db.session.delete(spot)
        db.session.commit()
        clear_option_cache()
        write_log("删除景点", f"删除景点：{name}")
        flash("景点已删除。", "success")
    except Exception:
        db.session.rollback()
        flash("景点删除失败，请稍后重试。", "danger")
    total = ScenicSpot.query.count()
    page = clamp_page(total, page, per_page)
    return redirect(url_for("admin_spots", page=page, per_page=per_page))


@app.route("/admin/users")
@admin_required
def admin_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=users)


@app.route("/admin/comments")
@admin_required
def admin_comments():
    comments = Comment.query.order_by(Comment.created_at.desc()).all()
    return render_template("admin/comments.html", comments=comments)


@app.route("/admin/comments/<int:comment_id>/delete", methods=["POST"])
@admin_required
def admin_comment_delete(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    try:
        detail = f"删除 {comment.user.username} 对 {comment.spot.name} 的评论"
        db.session.delete(comment)
        db.session.commit()
        write_log("删除评论", detail)
        flash("评论已删除。", "success")
    except Exception:
        db.session.rollback()
        flash("评论删除失败，请稍后重试。", "danger")
    return redirect(url_for("admin_comments"))


@app.route("/admin/logs")
@admin_required
def admin_logs():
    page, per_page = get_page_args(20, ADMIN_LOG_PER_PAGE_OPTIONS)
    pagination = (
        SystemLog.query
        .options(joinedload(SystemLog.user))
        .order_by(SystemLog.created_at.desc(), SystemLog.id.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )
    if pagination.pages and page > pagination.pages:
        return redirect(url_for("admin_logs", page=pagination.pages, per_page=per_page))
    result_start = (pagination.page - 1) * pagination.per_page + 1 if pagination.total else 0
    result_end = min(pagination.page * pagination.per_page, pagination.total)
    return render_template(
        "admin/logs.html",
        logs=pagination.items,
        pagination=pagination,
        per_page=per_page,
        per_page_options=ADMIN_LOG_PER_PAGE_OPTIONS,
        result_start=result_start,
        result_end=result_end,
    )


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", title="页面不存在", message="你访问的页面不存在或已被删除。"), 404


@app.errorhandler(500)
def server_error(_error):
    db.session.rollback()
    return render_template("error.html", title="系统提示", message="系统暂时无法完成请求，请稍后重试。"), 500


if __name__ == "__main__":
    app.run(debug=True)
