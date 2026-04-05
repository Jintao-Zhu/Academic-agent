from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend import models, schemas
from backend.database import get_db

router = APIRouter(
    prefix="/api/tasks",
    tags=["Tasks (解析任务)"]
)


@router.get(
    "/{task_id}",
    response_model=schemas.ParseTaskResponse,
    summary="查询任务状态",
    description="根据任务 ID 查询解析任务的执行状态，可用于前端轮询。",
)
def get_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(models.ParseTask).filter(models.ParseTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task
