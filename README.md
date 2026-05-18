# 旅游景点推荐系统

Travel Recommendation System

这是一个基于 Flask 和 MySQL 的旅游景点推荐系统，主要用于课程设计或综合实践项目。系统包含用户注册登录、景点浏览、搜索筛选、收藏评分、评论、浏览记录、推荐展示和后台管理等功能。

## 技术栈

- 后端：Python、Flask
- 数据库：MySQL
- ORM：Flask-SQLAlchemy
- 数据库驱动：PyMySQL
- 环境变量：python-dotenv
- 前端：HTML、CSS、JavaScript、Bootstrap
- 推荐功能：热门推荐、相似景点推荐、基于用户行为的个性化推荐

## 项目结构

```text
旅游景点推荐系统/
├── app.py                         # Flask 启动入口和路由
├── config.py                      # 配置读取和数据库连接配置
├── requirements.txt               # Python 依赖
├── README.md                      # 项目说明
├── TEST_CASES.md                  # 测试用例
├── .env.example                   # 环境变量示例
├── .gitignore                     # Git 忽略规则
├── travel_recommendation_system/
│   ├── __init__.py
│   ├── models.py                  # SQLAlchemy 数据模型
│   ├── recommendation.py          # 推荐算法相关逻辑
│   ├── time_utils.py              # 时间处理工具
│   └── services/
│       ├── __init__.py
│       └── amap_service.py        # 高德地图地理编码服务
├── scripts/
│   ├── init_db.py                 # 初始化或迁移数据库结构
│   ├── seed_data.py               # 导入演示数据
│   ├── import_kaggle_attractions.py
│   └── geocode_spots_amap.py
├── templates/                     # 页面模板
├── static/                        # CSS、JS、图片等静态资源
├── docs/                          # 数据库字段和数据导入说明
├── citydata/                      # 景点 CSV 数据
└── instance/                      # 本地运行产生的实例文件，不提交
```

## 环境要求

- Python 3.10 或以上版本
- MySQL 8.0 或 MariaDB
- pip

建议使用虚拟环境安装依赖，避免和系统 Python 环境混在一起。

## 安装依赖

```bash
python -m pip install -r requirements.txt
```

如果使用虚拟环境，可以先创建并启用：

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

macOS / Linux 启用虚拟环境时使用：

```bash
source .venv/bin/activate
```

## 数据库配置

先复制环境变量示例文件：

```bash
copy .env.example .env
```

macOS / Linux：

```bash
cp .env.example .env
```

然后根据本机 MySQL 配置修改 `.env`：

```text
SECRET_KEY=travel-recommendation-dev-secret
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=你的MySQL密码
MYSQL_DATABASE=travel_recommendation
```

如果需要使用高德地图相关功能，可以继续配置：

```text
AMAP_JS_KEY=你的高德Web端JS API Key
AMAP_SECURITY_CODE=你的高德安全密钥
AMAP_WEB_SERVICE_KEY=你的高德Web服务Key
```

`.env` 只用于本地开发和运行，不要提交到仓库。

## 初始化数据库

初始化数据库和表结构：

```bash
python scripts/init_db.py
```

如果已有旧表，脚本会尽量补充缺失字段，不会主动清空景点数据。

需要导入演示数据时执行：

```bash
python scripts/seed_data.py
```

注意：`seed_data.py` 会重建演示数据，适合本地测试或展示前恢复初始状态。

## 启动项目

```bash
python app.py
```

浏览器访问：

```text
http://127.0.0.1:5000
```

默认演示账号：

```text
管理员：admin / admin123
普通用户：user / user123
备用用户：traveler / user123
```

## 主要功能

用户端功能：

- 用户注册、登录、退出
- 景点列表浏览
- 关键词搜索
- 地区、城市、分类筛选
- 景点详情查看
- 收藏和取消收藏
- 景点评分
- 景点评论
- 浏览记录
- 个人中心资料维护
- 热门推荐、相似景点推荐和个性化推荐

后台管理功能：

- 后台统计首页
- 景点新增、修改、删除
- 用户列表查看
- 评论列表查看和删除
- 系统日志查看
- 景点分类、地区、数据来源等统计

## 数据导入说明

项目保留了 `citydata/` 目录中的 CSV 数据，也提供了 Kaggle 景点数据导入脚本。

导入前可以先进行小批量测试：

```bash
python scripts/import_kaggle_attractions.py --migrate-schema --dry-run --limit 100
```

正式导入：

```bash
python scripts/import_kaggle_attractions.py
```

常用参数：

```bash
python scripts/import_kaggle_attractions.py --limit 1000
python scripts/import_kaggle_attractions.py --city 上海
python scripts/import_kaggle_attractions.py --data-dir citydata
```

高德地图经纬度匹配脚本：

```bash
python scripts/geocode_spots_amap.py --dry-run
python scripts/geocode_spots_amap.py --limit 100
python scripts/geocode_spots_amap.py --city 北京 --limit 50
```

更多字段说明可以查看 `docs/` 目录。

## 注意事项

- `app.py` 是项目启动入口。
- `templates/` 和 `static/` 目录保存前端页面和资源。
- `.env`、虚拟环境、缓存、日志、浏览器测试配置、压缩包和本地数据库文件不应提交。
- 数据库连接失败时，先检查 MySQL 是否启动，再检查 `.env` 中的账号、密码、端口和数据库名。
- 如果修改了数据模型，建议先在本地数据库验证，再整理对应的初始化或迁移脚本。
