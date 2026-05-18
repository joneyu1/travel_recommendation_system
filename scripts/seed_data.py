from datetime import timedelta
import sys
from pathlib import Path

import pymysql
from pymysql.err import OperationalError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import app, ensure_views_ready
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
from travel_recommendation_system.time_utils import beijing_now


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


def image(seed):
    return f"https://picsum.photos/seed/{seed}/900/600"


def seed():
    ensure_database_exists()
    with app.app_context():
        db.drop_all()
        db.create_all()

        admin = User(username="admin", nickname="系统管理员", role="admin", phone="13800000000", email="admin@example.com")
        admin.set_password("admin123")
        user = User(username="user", nickname="演示用户", role="user", gender="女", phone="13900000000", email="user@example.com")
        user.set_password("user123")
        user2 = User(username="traveler", nickname="旅行达人", role="user", gender="男", phone="13700000000", email="traveler@example.com")
        user2.set_password("user123")
        db.session.add_all([admin, user, user2])
        db.session.flush()

        spots_data = [
            ("故宫博物院", "北京", "历史文化", "明清两代皇家宫殿，宫殿建筑规模宏大，文物馆藏丰富，是了解中国古代宫廷文化的重要景点。", "gugong", 60, "08:30-17:00"),
            ("颐和园", "北京", "城市公园", "以昆明湖和万寿山为主体的大型皇家园林，湖光山色与古典建筑相互映衬。", "yiheyuan", 30, "06:30-18:00"),
            ("八达岭长城", "北京", "历史文化", "长城的重要关隘之一，城墙雄伟壮观，适合登高远眺和历史文化研学。", "badaling", 40, "07:30-16:30"),
            ("上海迪士尼度假区", "上海", "主题乐园", "融合游乐设施、演出巡游和主题商业街区，适合家庭亲子和年轻游客。", "disney", 399, "08:30-21:30"),
            ("上海博物馆", "上海", "博物馆", "馆藏青铜器、陶瓷、书画等文物，展示中国古代艺术与城市文化。", "shanghai-museum", 0, "09:00-17:00"),
            ("杭州西湖", "浙江", "山水景区", "以湖泊、堤桥、古迹和园林闻名，四季景色各具特色，是江南山水代表。", "west-lake", 0, "全天开放"),
            ("乌镇", "浙江", "古镇古城", "典型江南水乡古镇，保留石桥、河道和传统民居，夜景尤其适合游览拍照。", "wuzhen", 150, "09:00-22:00"),
            ("苏州拙政园", "江苏", "历史文化", "中国古典园林代表，空间布局精巧，亭台水榭体现江南园林美学。", "zhuozhengyuan", 80, "07:30-17:30"),
            ("南京夫子庙秦淮风光带", "江苏", "历史文化", "集历史街区、秦淮夜游和地方小吃于一体，适合城市文化体验。", "qinhuai", 0, "全天开放"),
            ("黄山风景区", "安徽", "自然风光", "以奇松、怪石、云海、温泉著称，是中国山岳景观的代表。", "huangshan", 190, "06:30-17:30"),
            ("九寨沟", "四川", "自然风光", "以高山湖泊、瀑布群和彩林景观闻名，水色层次丰富，生态环境优美。", "jiuzhaigou", 169, "08:00-17:00"),
            ("成都大熊猫繁育研究基地", "四川", "城市公园", "近距离了解大熊猫保护与繁育科普，适合亲子和科普研学游。", "panda-base", 55, "07:30-18:00"),
            ("丽江古城", "云南", "古镇古城", "具有纳西族文化特色的世界文化遗产，街巷、水系和民居保存较完整。", "lijiang", 50, "全天开放"),
            ("大理洱海", "云南", "山水景区", "湖泊、苍山和白族村落组成慢旅行线路，适合骑行和摄影。", "erhai", 0, "全天开放"),
            ("西安秦始皇兵马俑", "陕西", "博物馆", "展示秦代陶俑军阵和考古成果，是了解秦汉历史的重要窗口。", "terracotta", 120, "08:30-17:00"),
            ("华山", "陕西", "自然风光", "以险峻山势和登山线路著称，适合喜欢挑战和山岳风景的游客。", "huashan", 160, "07:00-19:00"),
            ("桂林漓江", "广西", "山水景区", "喀斯特峰林与江水相连，乘船游览可欣赏典型山水画卷。", "lijiang-river", 215, "08:00-16:30"),
            ("三亚亚龙湾", "海南", "自然风光", "海水清澈、沙滩细软，适合滨海度假、潜水和亲子休闲。", "yalongbay", 0, "全天开放"),
            ("张家界国家森林公园", "湖南", "自然风光", "石英砂岩峰林地貌独特，山谷、栈道和索道构成丰富游览体验。", "zhangjiajie", 227, "07:00-18:00"),
            ("武汉东湖", "湖北", "城市公园", "城市湖泊型景区，绿道、花海和湖岸风景适合休闲游览。", "east-lake", 0, "全天开放"),
            ("洛阳龙门石窟", "河南", "历史文化", "大型石窟艺术群，展现北魏至唐代佛教造像艺术。", "longmen", 90, "08:00-18:00"),
            ("厦门鼓浪屿", "福建", "古镇古城", "岛上历史建筑、音乐文化和海滨街巷丰富，适合慢行游览。", "gulangyu", 35, "全天开放"),
            ("广州长隆旅游度假区", "广东", "主题乐园", "包含野生动物世界、水上乐园和欢乐世界，娱乐项目丰富。", "chimelong", 300, "09:30-18:00"),
            ("重庆洪崖洞", "重庆", "历史文化", "依山而建的吊脚楼风貌街区，夜景、江景和地方美食集中。", "hongyadong", 0, "11:00-23:00"),
            ("贵州黄果树瀑布", "贵州", "自然风光", "中国著名大瀑布景观，水量丰沛时气势壮观，周边溶洞峡谷资源丰富。", "huangguoshu", 160, "07:30-18:00"),
        ]

        spots = []
        for name, region, category, description, seed_name, price, hours in spots_data:
            spots.append(
                ScenicSpot(
                    name=name,
                    region=region,
                    category=category,
                    description=description,
                    image_url=image(seed_name),
                    ticket_price=price,
                    opening_hours=hours,
                )
            )
        db.session.add_all(spots)
        db.session.flush()

        comments = [
            Comment(user_id=user.id, spot_id=spots[0].id, content="馆藏和建筑都很震撼，适合答辩截图展示。"),
            Comment(user_id=user.id, spot_id=spots[5].id, content="西湖风景很耐看，步行和骑行都很方便。"),
            Comment(user_id=user.id, spot_id=spots[10].id, content="水景层次丰富，自然风光类推荐很合适。"),
            Comment(user_id=user2.id, spot_id=spots[3].id, content="项目丰富，亲子出游体验不错。"),
            Comment(user_id=user2.id, spot_id=spots[14].id, content="历史文化和博物馆展示结合得很好。"),
            Comment(user_id=user2.id, spot_id=spots[18].id, content="山峰景观非常有辨识度，推荐算法可以明显体现热度。"),
        ]
        db.session.add_all(comments)

        ratings = [
            Rating(user_id=user.id, spot_id=spots[0].id, score=5),
            Rating(user_id=user.id, spot_id=spots[5].id, score=5),
            Rating(user_id=user.id, spot_id=spots[10].id, score=5),
            Rating(user_id=user.id, spot_id=spots[12].id, score=4),
            Rating(user_id=user.id, spot_id=spots[16].id, score=4),
            Rating(user_id=user2.id, spot_id=spots[3].id, score=5),
            Rating(user_id=user2.id, spot_id=spots[6].id, score=4),
            Rating(user_id=user2.id, spot_id=spots[14].id, score=5),
            Rating(user_id=user2.id, spot_id=spots[18].id, score=5),
            Rating(user_id=user2.id, spot_id=spots[22].id, score=4),
        ]
        db.session.add_all(ratings)

        favorites = [
            Favorite(user_id=user.id, spot_id=spots[0].id),
            Favorite(user_id=user.id, spot_id=spots[5].id),
            Favorite(user_id=user.id, spot_id=spots[10].id),
            Favorite(user_id=user2.id, spot_id=spots[3].id),
            Favorite(user_id=user2.id, spot_id=spots[14].id),
            Favorite(user_id=user2.id, spot_id=spots[18].id),
        ]
        db.session.add_all(favorites)

        now = beijing_now()
        histories = []
        popular_indexes = [0, 0, 0, 5, 5, 10, 10, 18, 18, 18, 3, 14, 16, 23]
        for index, spot_index in enumerate(popular_indexes):
            histories.append(
                BrowseHistory(
                    user_id=user.id if index % 2 == 0 else user2.id,
                    spot_id=spots[spot_index].id,
                    created_at=now - timedelta(hours=index),
                )
            )
        for index, spot in enumerate(spots[:12]):
            histories.append(
                BrowseHistory(
                    user_id=user.id,
                    spot_id=spot.id,
                    created_at=now - timedelta(days=1, hours=index),
                )
            )
        db.session.add_all(histories)

        logs = [
            SystemLog(user_id=admin.id, action="初始化数据", detail="创建管理员、演示用户和景点演示数据", ip_address="seed"),
            SystemLog(user_id=user.id, action="用户登录", detail="演示用户登录系统", ip_address="seed"),
            SystemLog(user_id=user.id, action="收藏景点", detail="收藏故宫博物院", ip_address="seed"),
            SystemLog(user_id=user.id, action="景点评分", detail="为杭州西湖评分：5", ip_address="seed"),
            SystemLog(user_id=user2.id, action="发表评论", detail="评论张家界国家森林公园", ip_address="seed"),
        ]
        db.session.add_all(logs)

        db.session.commit()
        ensure_views_ready(force=True)
        print("演示数据导入完成。")
        print("管理员账号：admin / admin123")
        print("普通用户账号：user / user123")


if __name__ == "__main__":
    try:
        seed()
    except RuntimeError as exc:
        print(exc)
