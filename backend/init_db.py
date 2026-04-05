# 文件位置：backend/init_db.py
from backend.database import engine, Base
import backend.models

print("正在初始化本地数据库...")
# 扫描 models.py 中的类，在 structura.db 中建表
Base.metadata.create_all(bind=engine)
print("✅ 数据库表创建成功！本地 structura.db 已生成。")
