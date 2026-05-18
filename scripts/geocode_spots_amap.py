from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import or_


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import app  # noqa: E402
from config import Config  # noqa: E402
from travel_recommendation_system.models import ScenicSpot, db  # noqa: E402
from travel_recommendation_system.services.amap_service import (  # noqa: E402
    GEOCODE_FAILED,
    build_geocode_queries,
    geocode_spot,
    get_last_error,
    resolve_spot_location,
)


def parse_args():
    parser = argparse.ArgumentParser(description="使用高德 Web 服务批量匹配景点经纬度")
    parser.add_argument("--limit", type=int, default=50, help="本次最多处理多少条，默认 50")
    parser.add_argument("--region", default="", help="只处理指定省份/地区的景点，例如 北京、浙江、广东")
    parser.add_argument("--province", default="", help="--region 的别名，只处理指定省份/地区")
    parser.add_argument("--city", default="", help="只处理指定城市的景点")
    parser.add_argument("--dry-run", action="store_true", help="只请求并打印结果，不写入数据库")
    parser.add_argument("--retry-failed", action="store_true", help="重新请求已标记为 geocode_failed 的景点")
    parser.add_argument("--geocode-only", action="store_true", help="只使用地理编码接口，不消耗关键字搜索月配额")
    parser.add_argument("--sleep", type=float, default=0.4, help="每次请求后的等待秒数，默认 0.4 秒，避免超过 QPS")
    return parser.parse_args()


def get_pending_spots(region, city, limit, retry_failed=False):
    query = ScenicSpot.query.filter(or_(ScenicSpot.longitude.is_(None), ScenicSpot.latitude.is_(None)))
    if not retry_failed:
        query = query.filter(
            or_(
                ScenicSpot.amap_location_status.is_(None),
                ScenicSpot.amap_location_status != GEOCODE_FAILED,
            )
        )
    if region:
        query = query.filter(ScenicSpot.region == region)
    if city:
        query = query.filter(ScenicSpot.city == city)
    query = query.order_by(ScenicSpot.id.asc())
    if limit:
        query = query.limit(limit)
    return query.all()


def main():
    args = parse_args()
    if args.limit <= 0:
        raise SystemExit("--limit 必须大于 0，避免一次性处理过多数据")
    if not Config.AMAP_WEB_SERVICE_KEY:
        raise SystemExit("未配置 AMAP_WEB_SERVICE_KEY，无法调用高德 Web 服务地理编码")

    region = args.region.strip() or args.province.strip()
    city = args.city.strip()

    with app.app_context():
        spots = get_pending_spots(region, city, args.limit, retry_failed=args.retry_failed)
        if not spots:
            print("没有需要处理的景点。")
            return

        success_count = 0
        failed_count = 0
        for index, spot in enumerate(spots, start=1):
            queries = build_geocode_queries(spot)
            if args.dry_run:
                result = resolve_spot_location(
                    spot,
                    request_interval=args.sleep,
                    retry_failed=args.retry_failed,
                    geocode_only=args.geocode_only,
                )
                if result:
                    success_count += 1
                    print(f"[{index}/{len(spots)}] DRY-RUN {spot.name}: {result[0]}, {result[1]} | {queries}")
                else:
                    failed_count += 1
                    error_text = get_last_error()
                    suffix = f" | {error_text}" if error_text else ""
                    print(f"[{index}/{len(spots)}] DRY-RUN {spot.name}: 未匹配 | {queries}{suffix}")
                db.session.rollback()
                continue

            result = geocode_spot(
                spot,
                request_interval=args.sleep,
                retry_failed=args.retry_failed,
                geocode_only=args.geocode_only,
            )
            if result:
                success_count += 1
                print(f"[{index}/{len(spots)}] OK {spot.name}: {result[0]}, {result[1]}")
            else:
                failed_count += 1
                error_text = get_last_error()
                suffix = f" | {error_text}" if error_text else ""
                print(f"[{index}/{len(spots)}] FAIL {spot.name}: 未匹配{suffix}")

        print(f"处理完成：成功 {success_count} 条，失败 {failed_count} 条。")


if __name__ == "__main__":
    main()
