# 文件位置：backend/database.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# 数据库将保存在项目根目录下，名为 structura.db
SQLALCHEMY_DATABASE_URL = "sqlite:///./structura.db"

# connect_args={"check_same_thread": False} 是 SQLite 配合 FastAPI 异步机制的必须设置
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# FastAPI 依赖注入：每次请求获取一个独立的数据库会话
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
