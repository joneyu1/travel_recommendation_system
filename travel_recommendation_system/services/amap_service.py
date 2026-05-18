import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from config import Config
from travel_recommendation_system.models import db
from travel_recommendation_system.time_utils import beijing_now


AMAP_GEOCODE_URL = "https://restapi.amap.com/v3/geocode/geo"
AMAP_PLACE_TEXT_URL = "https://restapi.amap.com/v3/place/text"
GEOCODE_SUCCESS = "geocode_success"
GEOCODE_FAILED = "geocode_failed"
_last_error = ""

AMAP_ERROR_HINTS = {
    "10001": "Key 不正确或不存在，请检查 AMAP_WEB_SERVICE_KEY。",
    "10003": "访问已超出日访问量，请检查高德控制台配额。",
    "10004": "单位时间访问过于频繁，请降低批量脚本 limit 或增加请求间隔。",
    "10009": "Key 的服务平台不匹配：后端地理编码必须使用“Web服务”Key，不是“Web端(JS API)”Key。",
    "10010": "IP 访问受限，请检查 Web服务 Key 的 IP 白名单。",
}


def _clean(value):
    text = str(value or "").strip()
    text = re.sub(r"^地址[:：]\s*", "", text)
    text = re.sub(r"\s+", "", text)
    return text


def _clean_name(value):
    text = _clean(value)
    text = re.sub(r"[A-Za-z][A-Za-z0-9'’().,&\-\s]+", "", text)
    text = re.sub(r"\s+", "", text).strip()
    return text or _clean(value)


def _set_last_error(message):
    global _last_error
    _last_error = message[:300] if message else ""


def get_last_error():
    return _last_error


def _has_location(spot):
    return spot.longitude is not None and spot.latitude is not None


def build_geocode_queries(spot):
    address = _clean(getattr(spot, "address", ""))
    city = _clean(getattr(spot, "city", ""))
    region = _clean(getattr(spot, "region", ""))
    name = _clean_name(getattr(spot, "name", ""))
    raw_name = _clean(getattr(spot, "name", ""))

    candidates = [
        address,
        f"{city}{name}" if city and name else "",
        f"{region}{city}{name}" if region and city and name else "",
        f"{region}{name}" if region and name else "",
        name,
        raw_name if raw_name != name else "",
    ]

    queries = []
    for candidate in candidates:
        if candidate and candidate not in queries:
            queries.append(candidate)
    return queries


def _request_json(url, params):
    _set_last_error("")
    try:
        with urlopen(f"{url}?{urlencode(params)}", timeout=8) as response:
            payload = response.read().decode("utf-8")
        data = json.loads(payload)
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        _set_last_error(f"请求高德接口失败：{exc}")
        return None

    if data.get("status") != "1":
        info = data.get("info") or "UNKNOWN_ERROR"
        infocode = data.get("infocode") or ""
        hint = AMAP_ERROR_HINTS.get(infocode, "")
        hint_text = f"。处理建议：{hint}" if hint else ""
        _set_last_error(f"高德接口返回失败：{info} {infocode}{hint_text}".strip())
        return None
    return data


def _parse_location(location):
    location = _clean(location)
    if "," not in location:
        return None
    lng_text, lat_text = location.split(",", 1)
    try:
        return float(lng_text), float(lat_text)
    except ValueError:
        return None


def request_geocode(address, city=""):
    key = Config.AMAP_WEB_SERVICE_KEY
    if not key or not address:
        return None

    params = {
        "key": key,
        "address": address,
        "output": "JSON",
    }
    if city:
        params["city"] = city

    data = _request_json(AMAP_GEOCODE_URL, params)
    if not data:
        return None

    for item in data.get("geocodes") or []:
        result = _parse_location(item.get("location"))
        if result:
            return result
    _set_last_error("高德地理编码无结果")
    return None


def request_place_search(keyword, city=""):
    key = Config.AMAP_WEB_SERVICE_KEY
    if not key or not keyword:
        return None

    params = {
        "key": key,
        "keywords": keyword,
        "output": "JSON",
        "offset": 5,
        "page": 1,
        "extensions": "base",
    }
    if city:
        params["city"] = city
        params["citylimit"] = "true"

    data = _request_json(AMAP_PLACE_TEXT_URL, params)
    if not data:
        return None

    for item in data.get("pois") or []:
        result = _parse_location(item.get("location"))
        if result:
            return result
    _set_last_error("高德关键字搜索无结果")
    return None


def resolve_spot_location(spot, request_interval=0, retry_failed=False, geocode_only=False):
    if _has_location(spot):
        return spot.longitude, spot.latitude
    if spot.amap_location_status == GEOCODE_FAILED and not retry_failed:
        return None
    if not Config.AMAP_WEB_SERVICE_KEY:
        return None

    city_hint = _clean(getattr(spot, "city", "")) or _clean(getattr(spot, "region", ""))
    for query in build_geocode_queries(spot):
        if geocode_only:
            result = request_geocode(query, city=city_hint)
        else:
            result = request_place_search(query, city=city_hint) or request_geocode(query, city=city_hint)
        if request_interval:
            time.sleep(request_interval)
        if result:
            return result
    return None


def geocode_spot(spot, request_interval=0, retry_failed=False, geocode_only=False):
    """
    根据景点地址信息获取经纬度。
    如果已有经纬度，直接返回。
    如果没有配置 AMAP_WEB_SERVICE_KEY，返回 None。
    成功后写入 spot.longitude / spot.latitude。
    """
    if _has_location(spot):
        return spot.longitude, spot.latitude
    if spot.amap_location_status == GEOCODE_FAILED and not retry_failed:
        return None
    if not Config.AMAP_WEB_SERVICE_KEY:
        return None

    result = resolve_spot_location(
        spot,
        request_interval=request_interval,
        retry_failed=retry_failed,
        geocode_only=geocode_only,
    )
    try:
        if result:
            spot.longitude, spot.latitude = result
            spot.amap_location_status = GEOCODE_SUCCESS
        else:
            spot.amap_location_status = GEOCODE_FAILED
        spot.amap_updated_at = beijing_now()
        db.session.commit()
    except Exception:
        db.session.rollback()
        return None
    return result
