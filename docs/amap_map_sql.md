# 高德地图经纬度字段迁移 SQL

项目当前没有引入 Flask-Migrate 等迁移工具。优先执行下面的初始化命令，它会自动检查 `scenic_spots` 表并补充缺失字段，不会删除或覆盖已有景点数据。

```bash
python scripts/init_db.py
```

如果需要手动迁移，也可以执行下面的 `ALTER TABLE` 语句。

```sql
ALTER TABLE scenic_spots ADD COLUMN longitude FLOAT NULL;
ALTER TABLE scenic_spots ADD COLUMN latitude FLOAT NULL;
ALTER TABLE scenic_spots ADD COLUMN amap_location_status VARCHAR(50) NULL;
ALTER TABLE scenic_spots ADD COLUMN amap_updated_at DATETIME NULL;
```

如果是全新的开发数据库，也可以直接初始化：

```bash
python scripts/init_db.py
```

如果需要重置演示数据：

```bash
python scripts/seed_data.py
```
