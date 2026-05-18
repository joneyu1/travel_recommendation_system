# Kaggle 景点数据字段迁移 SQL

项目当前没有 Flask-Migrate / Alembic 迁移目录时，可以在不删除已有数据的前提下，为 `scenic_spots` 表补充 Kaggle 导入需要的字段。

推荐优先使用导入脚本的自动补列参数：

```bash
python scripts/import_kaggle_attractions.py --migrate-schema --dry-run --limit 100
```

`--migrate-schema` 会先检查 `scenic_spots` 表，只对缺失字段执行 `ALTER TABLE ADD COLUMN`；已有字段会跳过。`--dry-run` 不会写入景点数据，但表结构迁移仍会执行。

如果需要手动执行 SQL，建议先备份数据库。以下 SQL 面向 MySQL；如果某些字段已经存在，请删除对应的 `ADD COLUMN` 行后再执行。

```sql
ALTER TABLE scenic_spots
    ADD COLUMN city VARCHAR(80) DEFAULT '' AFTER region,
    ADD COLUMN address VARCHAR(500) DEFAULT '' AFTER city,
    ADD COLUMN ticket_info VARCHAR(255) DEFAULT '' AFTER ticket_price,
    ADD COLUMN source_url VARCHAR(500) DEFAULT '' AFTER opening_hours,
    ADD COLUMN source_rating FLOAT NULL AFTER source_url,
    ADD COLUMN suggested_duration VARCHAR(120) DEFAULT '' AFTER source_rating,
    ADD COLUMN suggested_season VARCHAR(120) DEFAULT '' AFTER suggested_duration,
    ADD COLUMN tips TEXT AFTER suggested_season,
    ADD COLUMN data_source VARCHAR(80) DEFAULT '' AFTER tips;
```

可选索引。列表页筛选和分页会频繁使用地区、城市、类别和名称字段；如果索引已存在，请跳过对应语句：

```sql
CREATE INDEX idx_scenic_spots_region ON scenic_spots (region);
CREATE INDEX idx_scenic_spots_city ON scenic_spots (city);
CREATE INDEX idx_scenic_spots_category ON scenic_spots (category);
CREATE INDEX idx_scenic_spots_name ON scenic_spots (name);
CREATE INDEX idx_scenic_spots_data_source ON scenic_spots (data_source);
```

如果你使用 Flask-Migrate，可以改用：

```bash
flask db migrate -m "add kaggle attraction fields"
flask db upgrade
```

不要使用 `DROP TABLE`、`db.drop_all()` 或重新运行会清空数据的脚本来迁移生产/已有数据。
