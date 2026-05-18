"""Import Kaggle China City Attraction Details CSV files into ScenicSpot.

The script reads local CSV files only. It never downloads from Kaggle and never
touches kaggle.json or API tokens.
"""

from __future__ import annotations

import argparse
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import pandas as pd
except ImportError:
    pd = None

inspect = None
sql_text = None
SQLAlchemyError = Exception
app = None
db = None
ScenicSpot = None


STANDARD_DATA_DIR = PROJECT_ROOT / "data" / "china-city-attraction-details"
LEGACY_DATA_DIR = PROJECT_ROOT / "citydata"
DEFAULT_IMAGE_URL = "/static/images/default-spot.jpg"
DATA_SOURCE = "kaggle_qunar"
CSV_ENCODINGS = ("utf-8", "utf-8-sig", "gbk")

REQUIRED_COLUMNS = {
    "name",
    "region",
    "city",
    "address",
    "category",
    "description",
    "image_url",
    "ticket_price",
    "ticket_info",
    "opening_hours",
    "source_url",
    "source_rating",
    "suggested_duration",
    "suggested_season",
    "tips",
    "data_source",
}

MIGRATION_COLUMNS = [
    ("city", "city VARCHAR(80) DEFAULT ''"),
    ("address", "address VARCHAR(500) DEFAULT ''"),
    ("ticket_info", "ticket_info VARCHAR(255) DEFAULT ''"),
    ("source_url", "source_url VARCHAR(500) DEFAULT ''"),
    ("source_rating", "source_rating FLOAT NULL"),
    ("suggested_duration", "suggested_duration VARCHAR(120) DEFAULT ''"),
    ("suggested_season", "suggested_season VARCHAR(120) DEFAULT ''"),
    ("tips", "tips TEXT"),
    ("data_source", "data_source VARCHAR(80) DEFAULT ''"),
]

MYSQL_AFTER_COLUMNS = {
    "city": "region",
    "address": "city",
    "ticket_info": "ticket_price",
    "source_url": "opening_hours",
    "source_rating": "source_url",
    "suggested_duration": "source_rating",
    "suggested_season": "suggested_duration",
    "tips": "suggested_season",
    "data_source": "tips",
}


def build_city_region_map() -> dict[str, str]:
    grouped = {
        "北京": ["北京"],
        "上海": ["上海"],
        "重庆": ["重庆"],
        "天津": ["天津"],
        "河北": ["石家庄", "唐山", "秦皇岛", "邢台", "保定", "张家口", "承德", "沧州", "廊坊", "衡水", "坝上", "雄安新区"],
        "山西": ["太原", "大同", "阳泉", "长治", "晋城", "朔州", "晋中", "运城", "忻州", "临汾", "吕梁"],
        "内蒙古": ["呼和浩特", "包头", "赤峰", "通辽", "鄂尔多斯", "呼伦贝尔", "巴彦淖尔", "乌兰察布", "兴安盟", "锡林郭勒盟", "阿拉善盟"],
        "辽宁": ["沈阳", "大连", "鞍山", "抚顺", "本溪", "丹东", "营口", "阜新", "辽阳", "盘锦", "铁岭", "朝阳", "葫芦岛"],
        "吉林": ["吉林市", "四平", "辽源", "通化", "白山", "松原", "白城", "延边", "长白山"],
        "黑龙江": ["哈尔滨", "齐齐哈尔", "鸡西", "鹤岗", "双鸭山", "大庆", "伊春", "佳木斯", "七台河", "牡丹江", "黑河", "绥化", "大兴安岭"],
        "江苏": ["南京", "无锡", "徐州", "常州", "苏州", "南通", "连云港", "淮安", "扬州", "泰州", "宿迁"],
        "浙江": ["杭州", "宁波", "温州", "嘉兴", "湖州", "绍兴", "金华", "衢州", "舟山", "台州", "丽水"],
        "安徽": ["合肥", "芜湖", "蚌埠", "淮南", "马鞍山", "淮北", "铜陵", "安庆", "黄山", "滁州", "阜阳", "宿州", "六安", "亳州", "宣城", "巢湖", "太湖"],
        "福建": ["福州", "厦门", "莆田", "三明", "泉州", "漳州", "龙岩", "宁德"],
        "江西": ["南昌", "景德镇", "萍乡", "九江", "新余", "鹰潭", "赣州", "吉安", "宜春", "抚州", "上饶", "武功山"],
        "山东": ["济南", "青岛", "淄博", "枣庄", "东营", "烟台", "潍坊", "济宁", "泰安", "威海", "日照", "莱芜", "临沂", "德州", "聊城", "滨州", "菏泽"],
        "河南": ["郑州", "开封", "洛阳", "平顶山", "安阳", "鹤壁", "新乡", "焦作", "濮阳", "许昌", "漯河", "三门峡", "南阳", "商丘", "信阳", "周口", "驻马店", "济源"],
        "湖北": ["武汉", "黄石", "十堰", "宜昌", "襄阳", "鄂州", "孝感", "荆州", "黄冈", "咸宁", "随州", "恩施", "仙桃", "潜江", "天门", "神农架"],
        "湖南": ["长沙", "株洲", "湘潭", "衡阳", "邵阳", "岳阳", "常德", "张家界", "益阳", "郴州", "永州", "怀化", "娄底", "湘西"],
        "广东": ["广州", "深圳", "珠海", "汕头", "佛山", "韶关", "河源", "梅州", "惠州", "汕尾", "东莞", "中山", "江门", "阳江", "湛江", "茂名", "肇庆", "清远", "潮州", "揭阳", "云浮"],
        "广西": ["南宁", "柳州", "桂林", "梧州", "北海", "防城港", "钦州", "贵港", "玉林", "百色", "贺州", "河池", "来宾", "崇左"],
        "海南": ["海口", "三亚", "三沙", "儋州", "五指山", "琼海", "万宁", "东方", "定安", "屯昌", "澄迈", "临高", "白沙", "昌江", "乐东", "陵水", "保亭", "琼中"],
        "四川": ["成都", "自贡", "攀枝花", "泸州", "德阳", "绵阳", "广元", "遂宁", "内江", "乐山", "南充", "眉山", "宜宾", "广安", "达州", "雅安", "巴中", "资阳", "阿坝", "甘孜", "凉山"],
        "贵州": ["贵阳", "六盘水", "遵义", "安顺", "毕节", "铜仁", "黔西南", "黔东南", "黔南"],
        "云南": ["昆明", "曲靖", "玉溪", "保山", "昭通", "丽江", "普洱", "临沧", "楚雄州", "红河", "文山", "西双版纳", "大理", "德宏", "怒江", "迪庆"],
        "西藏": ["拉萨", "日喀则", "林芝", "山南", "那曲", "阿里"],
        "陕西": ["西安", "铜川", "宝鸡", "咸阳", "渭南", "延安", "汉中", "榆林", "安康", "商洛", "青木川"],
        "甘肃": ["兰州", "嘉峪关", "金昌", "白银", "天水", "武威", "张掖", "酒泉", "庆阳", "定西", "陇南"],
        "宁夏": ["银川", "石嘴山", "吴忠", "固原", "中卫"],
        "新疆": ["乌鲁木齐", "克拉玛依", "吐鲁番", "哈密", "昌吉", "博尔塔拉", "巴音郭楞", "阿克苏", "克孜勒苏柯尔克孜", "喀什", "和田", "伊犁", "塔城", "阿勒泰", "石河子", "阿拉尔", "图木舒克", "五家渠", "北屯", "铁门关", "双河", "可克达拉", "昆玉"],
    }
    result: dict[str, str] = {}
    for region, cities in grouped.items():
        for city in cities:
            result[city] = region
    return result


CITY_REGION_MAP = build_city_region_map()
ENGLISH_CITY_MAP = {
    "beijing": "北京",
    "shanghai": "上海",
    "chongqing": "重庆",
    "tianjin": "天津",
    "chengdu": "成都",
    "hangzhou": "杭州",
    "nanjing": "南京",
    "guangzhou": "广州",
    "shenzhen": "深圳",
    "xian": "西安",
    "xi_an": "西安",
    "wuhan": "武汉",
    "changsha": "长沙",
    "kunming": "昆明",
    "guilin": "桂林",
    "nanning": "南宁",
    "xiamen": "厦门",
    "fuzhou": "福州",
    "qingdao": "青岛",
    "jinan": "济南",
    "sanya": "三亚",
    "haikou": "海口",
}

FIELD_ALIASES = {
    "name": ["name", "location_name", "location name", "title", "景点名称", "名称", "名字"],
    "city": ["city", "城市", "所在城市"],
    "province": ["province", "region", "省份", "省", "地区", "行政区"],
    "category": ["category", "type", "tags", "tag", "分类", "类别", "类型", "标签"],
    "description": ["description", "introduction", "site introduction", "site_introduction", "intro", "景点介绍", "简介", "介绍"],
    "image_url": ["image_url", "image url", "image", "img", "photo", "picture", "图片", "图片地址", "图片链接"],
    "ticket": ["ticket", "ticket information", "ticket_info", "price", "门票", "门票信息", "价格", "票价"],
    "opening_hours": ["opening_hours", "opening hours", "open_time", "time", "开放时间", "营业时间"],
    "source_rating": ["rating", "score", "用户评分", "评分"],
    "source_url": ["url", "link", "source_url", "website", "链接", "来源链接"],
    "address": ["address", "地址", "详细地址"],
    "suggested_duration": ["suggested visit duration", "suggested_duration", "visit_duration", "建议游玩时长", "建议游玩时间", "建议时间"],
    "suggested_season": ["suggested season", "suggested_season", "best_season", "season", "建议游玩季节", "建议季节", "适宜季节"],
    "tips": ["tips", "tip", "小贴士", "游玩提示", "提示"],
}

CATEGORY_KEYWORDS = [
    ("博物馆", ["博物馆", "纪念馆", "展览馆", "陈列馆"]),
    ("主题乐园", ["乐园", "迪士尼", "游乐场", "欢乐谷", "度假区", "水世界"]),
    ("宗教寺庙", ["寺", "庙", "观", "佛", "塔", "教堂", "清真寺"]),
    ("古镇古城", ["古城", "古镇", "老街", "古街", "水乡"]),
    ("历史文化", ["遗址", "故居", "历史", "文化", "城墙", "陵", "宫", "祠", "碑", "古道"]),
    ("城市公园", ["公园", "植物园", "动物园", "园林", "湿地公园"]),
    ("海滨海岛", ["海", "岛", "沙滩", "湾", "码头", "海滩", "礁"]),
    ("山水景区", ["江", "湖", "山水", "峰", "洞", "溪", "瀑布", "峡"]),
    ("自然风光", ["山", "河", "峡谷", "森林", "瀑布", "草原", "湿地", "自然", "风景区", "国家公园"]),
]


def clean_column_name(name: object) -> str:
    value = str(name or "").strip().lower()
    value = re.sub(r"\s+", "_", value)
    value = re.sub(r"[^\w\u4e00-\u9fff]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value


NORMALIZED_ALIASES = {
    field: {clean_column_name(alias) for alias in aliases}
    for field, aliases in FIELD_ALIASES.items()
}


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    seen: dict[str, int] = {}
    columns = []
    for column in frame.columns:
        base = clean_column_name(column)
        if base in seen:
            seen[base] += 1
            columns.append(f"{base}_{seen[base]}")
        else:
            seen[base] = 0
            columns.append(base)
    frame = frame.copy()
    frame.columns = columns
    return frame


def pick_column(columns: list[str], field: str) -> str | None:
    aliases = NORMALIZED_ALIASES[field]
    for column in columns:
        if column in aliases:
            return column
    for column in columns:
        if any(alias and alias in column for alias in aliases):
            return column
    return None


def cell(row: pd.Series, column: str | None) -> str:
    if not column:
        return ""
    value = row.get(column, "")
    if pd.isna(value):
        return ""
    return str(value).strip()


def truncate(value: str, length: int) -> str:
    return value[:length] if value else ""


def parse_city_from_filename(path: Path) -> str:
    stem = path.stem.strip()
    normalized = clean_column_name(stem)
    return ENGLISH_CITY_MAP.get(normalized, stem)


def infer_region(city: str, province: str = "") -> str:
    province = province.strip()
    if province:
        return province
    return CITY_REGION_MAP.get(city, city)


def infer_category(name: str, description: str, address: str, tips: str) -> str:
    text = "".join([name or "", description or "", address or "", tips or ""])
    for category, keywords in CATEGORY_KEYWORDS:
        if any(keyword in text for keyword in keywords):
            return category
    return "综合景点"


def parse_rating(value: str) -> float | None:
    if not value:
        return None
    match = re.search(r"\d+(?:\.\d+)?", value)
    if not match:
        return None
    rating = float(match.group())
    if rating > 10:
        return None
    return rating


def parse_ticket(value: str) -> tuple[Decimal, str]:
    value = value.strip()
    if not value:
        return Decimal("0"), ""
    if "免费" in value or value.lower() in {"free", "0", "0.0"}:
        return Decimal("0"), value
    match = re.search(r"\d+(?:\.\d+)?", value.replace(",", ""))
    if not match:
        return Decimal("0"), value
    try:
        return Decimal(match.group()).quantize(Decimal("0.01")), value
    except (InvalidOperation, ValueError):
        return Decimal("0"), value


def resolve_data_dir(value: str | None) -> Path:
    if value:
        return Path(value).expanduser().resolve()
    if STANDARD_DATA_DIR.exists():
        return STANDARD_DATA_DIR
    if LEGACY_DATA_DIR.exists():
        print(f"未找到标准目录 {STANDARD_DATA_DIR}")
        print(f"检测到当前项目已有数据目录 {LEGACY_DATA_DIR}，本次将兼容读取该目录。")
        print("建议后续将数据放到 data/china-city-attraction-details/，便于 README 中的命令保持一致。")
        return LEGACY_DATA_DIR
    return STANDARD_DATA_DIR


def read_csv(path: Path) -> tuple[pd.DataFrame, str]:
    last_error: Exception | None = None
    for encoding in CSV_ENCODINGS:
        try:
            frame = pd.read_csv(path, encoding=encoding, on_bad_lines="skip")
            return normalize_columns(frame), encoding
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f"无法读取 CSV：{path}，已尝试编码 {', '.join(CSV_ENCODINGS)}。最后错误：{last_error}")


def find_existing(name: str, city: str, address: str) -> ScenicSpot | None:
    query = ScenicSpot.query.filter(ScenicSpot.name == name, ScenicSpot.city == city)
    if address:
        exact = query.filter(ScenicSpot.address == address).first()
        if exact:
            return exact
    return query.first()


def missing_model_columns() -> list[str]:
    inspector = inspect(db.engine)
    if not inspector.has_table(ScenicSpot.__tablename__):
        return []
    existing = {column["name"] for column in inspector.get_columns(ScenicSpot.__tablename__)}
    return sorted(REQUIRED_COLUMNS - existing)


def build_add_column_sql(column: str, definition: str) -> str:
    dialect_name = db.engine.dialect.name
    after_column = MYSQL_AFTER_COLUMNS.get(column)
    suffix = f" AFTER {after_column}" if dialect_name in {"mysql", "mariadb"} and after_column else ""
    return f"ALTER TABLE {ScenicSpot.__tablename__} ADD COLUMN {definition}{suffix}"


def migrate_missing_columns(missing: list[str]) -> list[str]:
    supported = {column for column, _ in MIGRATION_COLUMNS}
    unsupported = sorted(set(missing) - supported)
    migration_targets = [(column, definition) for column, definition in MIGRATION_COLUMNS if column in missing]

    if not migration_targets:
        return unsupported

    print("正在补充 scenic_spots 表缺失字段：")
    for column, definition in migration_targets:
        statement = build_add_column_sql(column, definition)
        print(f"- {column}")
        db.session.execute(sql_text(statement))
    db.session.commit()
    return unsupported


def build_spot_data(row: pd.Series, columns: dict[str, str | None], file_city: str) -> dict[str, object]:
    name = cell(row, columns["name"])
    city = cell(row, columns["city"]) or file_city
    province = cell(row, columns["province"])
    address = cell(row, columns["address"])
    description = cell(row, columns["description"]) or "暂无简介"
    tips = cell(row, columns["tips"])
    category = cell(row, columns["category"]) or infer_category(name, description, address, tips)
    image_url = cell(row, columns["image_url"]) or DEFAULT_IMAGE_URL
    ticket_price, ticket_info = parse_ticket(cell(row, columns["ticket"]))
    return {
        "name": truncate(name, 120),
        "region": truncate(infer_region(city, province), 80),
        "city": truncate(city, 80),
        "address": truncate(address, 500),
        "category": truncate(category, 80),
        "description": description,
        "image_url": truncate(image_url, 500),
        "ticket_price": ticket_price,
        "ticket_info": truncate(ticket_info, 255),
        "opening_hours": truncate(cell(row, columns["opening_hours"]), 120),
        "source_url": truncate(cell(row, columns["source_url"]), 500),
        "source_rating": parse_rating(cell(row, columns["source_rating"])),
        "suggested_duration": truncate(cell(row, columns["suggested_duration"]), 120),
        "suggested_season": truncate(cell(row, columns["suggested_season"]), 120),
        "tips": tips,
        "data_source": DATA_SOURCE,
    }


def import_file(path: Path, args: argparse.Namespace, remaining_limit: int | None) -> dict[str, int]:
    frame, encoding = read_csv(path)
    columns = {field: pick_column(list(frame.columns), field) for field in FIELD_ALIASES}
    file_city = parse_city_from_filename(path)
    stats = {"inserted": 0, "updated": 0, "skipped": 0, "filtered": 0}

    if not columns["name"]:
        stats["skipped"] = len(frame)
        print(f"{path.name}：未识别景点名称字段，已跳过 {len(frame)} 行。")
        return stats

    for _, row in frame.iterrows():
        if remaining_limit is not None and stats["inserted"] + stats["updated"] >= remaining_limit:
            break

        data = build_spot_data(row, columns, file_city)
        if not data["name"]:
            stats["skipped"] += 1
            continue
        if args.city and data["city"] != args.city:
            stats["filtered"] += 1
            continue

        existing = find_existing(str(data["name"]), str(data["city"]), str(data["address"]))
        if existing:
            stats["updated"] += 1
            if not args.dry_run:
                for key, value in data.items():
                    setattr(existing, key, value)
        else:
            stats["inserted"] += 1
            if not args.dry_run:
                db.session.add(ScenicSpot(**data))

    if args.dry_run:
        db.session.rollback()
    else:
        db.session.commit()

    print(
        f"{path.name}（{encoding}）：新增 {stats['inserted']}，更新 {stats['updated']}，"
        f"跳过 {stats['skipped']}，城市过滤 {stats['filtered']}"
    )
    return stats


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="导入 Kaggle 中国城市景点 CSV 数据。")
    parser.add_argument("--data-dir", help="CSV 数据目录，默认 data/china-city-attraction-details/，兼容 citydata/。")
    parser.add_argument("--limit", type=int, help="最多新增/更新多少条记录。")
    parser.add_argument("--city", help="只导入指定城市，例如：上海。")
    parser.add_argument("--dry-run", action="store_true", help="只预览统计，不写入数据库。")
    parser.add_argument("--migrate-schema", action="store_true", help="自动为旧 scenic_spots 表补充 Kaggle 导入需要的缺失字段。")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if pd is None:
        print("缺少依赖 pandas，请先执行：python -m pip install -r requirements.txt")
        print("或单独安装：python -m pip install pandas")
        return 1
    try:
        from sqlalchemy import inspect as sqlalchemy_inspect
        from sqlalchemy import text as sqlalchemy_text
        from sqlalchemy.exc import SQLAlchemyError as sqlalchemy_error

        from app import app as flask_app
        from travel_recommendation_system.models import ScenicSpot as scenic_spot_model
        from travel_recommendation_system.models import db as flask_db
    except ImportError as exc:
        print("缺少 Flask/SQLAlchemy 项目依赖，请先执行：python -m pip install -r requirements.txt")
        print(f"原始错误：{exc}")
        return 1

    global SQLAlchemyError, ScenicSpot, app, db, inspect, sql_text
    SQLAlchemyError = sqlalchemy_error
    ScenicSpot = scenic_spot_model
    app = flask_app
    db = flask_db
    inspect = sqlalchemy_inspect
    sql_text = sqlalchemy_text

    data_dir = resolve_data_dir(args.data_dir)
    csv_files = sorted(data_dir.rglob("*.csv")) if data_dir.exists() else []
    if not csv_files:
        print("没有找到本地 Kaggle CSV 数据文件。")
        print(f"请将数据解压到：{STANDARD_DATA_DIR}")
        print("也可以用 --data-dir 指定已有目录，例如：python scripts/import_kaggle_attractions.py --data-dir citydata")
        print("脚本只读取本地 CSV，不会自动下载数据集。")
        return 1

    totals = {"inserted": 0, "updated": 0, "skipped": 0, "filtered": 0}
    print(f"扫描目录：{data_dir}")
    print(f"发现 CSV 文件：{len(csv_files)} 个")
    if args.dry_run:
        print("当前为 dry-run 模式，不会写入数据库。")
        if args.migrate_schema:
            print("注意：--migrate-schema 会补充表结构，即使 dry-run 也会执行 ALTER TABLE。")

    try:
        with app.app_context():
            db.create_all()
            missing = missing_model_columns()
            if missing:
                if args.migrate_schema:
                    unsupported = migrate_missing_columns(missing)
                    if unsupported:
                        print("以下缺失字段不属于本次 Kaggle 增量字段，未自动处理：")
                        print(", ".join(unsupported))
                    missing = missing_model_columns()
                if missing:
                    print("数据库 scenic_spots 表缺少以下字段：")
                    print(", ".join(missing))
                    print("可执行：python scripts/import_kaggle_attractions.py --migrate-schema")
                    print("也可以手动执行 docs/kaggle_import_sql.md 中的 ALTER TABLE 语句，或重新初始化空数据库。")
                    return 1

            for path in csv_files:
                if args.limit is not None:
                    remaining = args.limit - totals["inserted"] - totals["updated"]
                    if remaining <= 0:
                        break
                else:
                    remaining = None
                try:
                    file_stats = import_file(path, args, remaining)
                except Exception as exc:
                    db.session.rollback()
                    print(f"{path.name}：读取或导入失败，已跳过。错误：{exc}")
                    totals["skipped"] += 1
                    continue
                for key in totals:
                    totals[key] += file_stats[key]
    except SQLAlchemyError as exc:
        print("数据库连接或写入失败。请确认 MySQL 已启动，并且已执行 python scripts/init_db.py 或迁移 SQL。")
        print(f"原始错误：{exc}")
        return 1

    print("导入完成：")
    print(
        f"新增 {totals['inserted']}，更新 {totals['updated']}，"
        f"跳过 {totals['skipped']}，城市过滤 {totals['filtered']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
