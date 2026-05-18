from collections import defaultdict

from sqlalchemy import case, func, or_

from travel_recommendation_system.models import BrowseHistory, Comment, Favorite, Rating, ScenicSpot, db


def _count_map(model):
    rows = db.session.query(model.spot_id, func.count(model.id)).group_by(model.spot_id).all()
    return {spot_id: count for spot_id, count in rows}


def _rating_stats_map(spot_ids=None):
    query = db.session.query(Rating.spot_id, func.avg(Rating.score), func.count(Rating.id))
    if spot_ids is not None:
        spot_ids = [spot_id for spot_id in spot_ids if spot_id]
        if not spot_ids:
            return {}
        query = query.filter(Rating.spot_id.in_(spot_ids))
    rows = query.group_by(Rating.spot_id).all()
    return {
        spot_id: {
            "avg": float(avg_score or 0),
            "count": int(count or 0),
        }
        for spot_id, avg_score, count in rows
    }


def get_hot_recommendations(limit=10):
    """热门推荐：浏览、收藏、评论、评分和平均分的加权综合排序。"""
    browse_counts = (
        db.session.query(BrowseHistory.spot_id, func.count(BrowseHistory.id).label("browse_count"))
        .group_by(BrowseHistory.spot_id)
        .subquery()
    )
    favorite_counts = (
        db.session.query(Favorite.spot_id, func.count(Favorite.id).label("favorite_count"))
        .group_by(Favorite.spot_id)
        .subquery()
    )
    comment_counts = (
        db.session.query(Comment.spot_id, func.count(Comment.id).label("comment_count"))
        .group_by(Comment.spot_id)
        .subquery()
    )
    rating_stats = (
        db.session.query(
            Rating.spot_id,
            func.avg(Rating.score).label("avg_score"),
            func.count(Rating.id).label("rating_count"),
        )
        .group_by(Rating.spot_id)
        .subquery()
    )

    browse_score = func.coalesce(browse_counts.c.browse_count, 0)
    favorite_score = func.coalesce(favorite_counts.c.favorite_count, 0) * 3
    comment_score = func.coalesce(comment_counts.c.comment_count, 0) * 2
    rating_count = func.coalesce(rating_stats.c.rating_count, 0)
    rating_score = case(
        (rating_stats.c.rating_count > 0, rating_stats.c.avg_score),
        else_=func.coalesce(ScenicSpot.source_rating, 0),
    )
    rating_weight = case((rating_stats.c.rating_count > 0, 2), else_=1.2)
    hot_score = browse_score + favorite_score + comment_score + rating_score * rating_weight + rating_count

    rows = (
        db.session.query(
            ScenicSpot,
            hot_score.label("hot_score"),
            rating_score.label("rating_score"),
            rating_count.label("rating_count"),
        )
        .outerjoin(browse_counts, browse_counts.c.spot_id == ScenicSpot.id)
        .outerjoin(favorite_counts, favorite_counts.c.spot_id == ScenicSpot.id)
        .outerjoin(comment_counts, comment_counts.c.spot_id == ScenicSpot.id)
        .outerjoin(rating_stats, rating_stats.c.spot_id == ScenicSpot.id)
        .order_by(hot_score.desc(), ScenicSpot.created_at.desc())
        .limit(limit)
        .all()
    )

    result = []
    for spot, score, rating, count in rows:
        spot.hot_score = round(float(score or 0), 2)
        spot.avg_score = round(float(rating or 0), 1)
        spot.rating_count = int(count or 0)
        result.append(spot)
    return result


def get_similar_spots(spot_id, limit=6):
    """相似景点推荐：TF-IDF + 余弦相似度，文本来自名称、地区、类别和简介。"""
    target = db.session.get(ScenicSpot, spot_id)
    if not target:
        return []

    rating_stats = (
        db.session.query(
            Rating.spot_id,
            func.avg(Rating.score).label("avg_score"),
            func.count(Rating.id).label("rating_count"),
        )
        .group_by(Rating.spot_id)
        .subquery()
    )
    rating_score = case(
        (rating_stats.c.rating_count > 0, rating_stats.c.avg_score),
        else_=func.coalesce(ScenicSpot.source_rating, 0),
    )
    view_score = func.coalesce(ScenicSpot.views, 0)

    def query_candidates(exclude_ids, category=None, row_limit=limit):
        query = (
            db.session.query(ScenicSpot, rating_score.label("rating_score"))
            .outerjoin(rating_stats, rating_stats.c.spot_id == ScenicSpot.id)
            .filter(~ScenicSpot.id.in_(exclude_ids))
        )
        if category:
            query = query.filter(func.trim(ScenicSpot.category) == category)
        return (
            query.order_by(
                view_score.desc(),
                rating_score.desc(),
                func.coalesce(rating_stats.c.rating_count, 0).desc(),
                ScenicSpot.id.desc(),
            )
            .limit(row_limit)
            .all()
        )

    target_category = (target.category or "").strip()
    same_category_rows = query_candidates({target.id}, target_category) if target_category else []

    recommendations = []
    seen_ids = {target.id}
    for spot, score in same_category_rows:
        spot.similarity = 1
        spot.avg_score = round(float(score or 0), 1)
        recommendations.append(spot)
        seen_ids.add(spot.id)

    if len(recommendations) < limit:
        fallback_rows = query_candidates(seen_ids, row_limit=limit - len(recommendations))
        for spot, score in fallback_rows:
            spot.similarity = 0
            spot.avg_score = round(float(score or 0), 1)
            recommendations.append(spot)
            seen_ids.add(spot.id)

    return recommendations[:limit]


def get_user_recommendations(user_id, limit=10):
    """个性化推荐：根据用户浏览、收藏、评分行为推断偏好的类别和地区。"""
    histories = BrowseHistory.query.filter_by(user_id=user_id).all()
    favorites = Favorite.query.filter_by(user_id=user_id).all()
    ratings = Rating.query.filter_by(user_id=user_id).all()

    if not histories and not favorites and not ratings:
        return get_hot_recommendations(limit)

    category_weight = defaultdict(float)
    region_weight = defaultdict(float)
    interacted_ids = set()
    favorite_ids = set()

    def add_preference(spot, weight):
        if not spot:
            return
        category_weight[spot.category] += weight
        region_weight[spot.region] += weight
        interacted_ids.add(spot.id)

    for item in histories:
        add_preference(item.spot, 1)

    for item in favorites:
        favorite_ids.add(item.spot_id)
        add_preference(item.spot, 3)

    for item in ratings:
        add_preference(item.spot, item.score * 1.5)

    if not category_weight and not region_weight:
        return get_hot_recommendations(limit)

    candidate_query = ScenicSpot.query.filter(~ScenicSpot.id.in_(favorite_ids or {0}))
    preference_filters = []
    if category_weight:
        preference_filters.append(ScenicSpot.category.in_(category_weight.keys()))
    if region_weight:
        preference_filters.append(ScenicSpot.region.in_(region_weight.keys()))
    if preference_filters:
        candidate_query = candidate_query.filter(or_(*preference_filters))
    candidates = (
        candidate_query.order_by(ScenicSpot.source_rating.desc(), ScenicSpot.id.desc())
        .limit(max(limit * 80, 300))
        .all()
    )
    rating_stats = _rating_stats_map([spot.id for spot in candidates])

    scored = []
    for spot in candidates:
        stats = rating_stats.get(spot.id, {"avg": 0, "count": 0})
        rating_score = stats["avg"] if stats["count"] else float(spot.source_rating or 0)
        score = category_weight.get(spot.category, 0) * 2
        score += region_weight.get(spot.region, 0) * 1.5
        score += rating_score * 0.8
        score += stats["count"] * 0.2
        if spot.id in interacted_ids:
            score -= 1
        spot.recommend_score = round(score, 2)
        spot.avg_score = round(rating_score, 1)
        scored.append((score, spot.created_at, spot))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    recommendations = [spot for score, _, spot in scored if score > 0][:limit]

    if len(recommendations) < limit:
        existing = {spot.id for spot in recommendations}
        for spot in get_hot_recommendations(limit * 2):
            if spot.id not in existing and spot.id not in favorite_ids:
                recommendations.append(spot)
            if len(recommendations) >= limit:
                break

    return recommendations[:limit]
