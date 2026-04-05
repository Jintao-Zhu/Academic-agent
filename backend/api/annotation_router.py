# 文件位置：backend/api/annotation_router.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend import models, schemas
from backend.database import get_db

router = APIRouter(
    prefix="/api/papers",
    tags=["Annotations (笔记与标注)"]
)


@router.get(
    "/{paper_id}/annotations",
    response_model=List[schemas.AnnotationResponse],
    summary="获取论文的所有标注",
)
def get_annotations(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    return (
        db.query(models.Annotation)
        .filter(models.Annotation.paper_id == paper_id)
        .order_by(models.Annotation.created_at.desc())
        .all()
    )


@router.post(
    "/{paper_id}/annotations",
    response_model=schemas.AnnotationResponse,
    summary="创建标注",
)
def create_annotation(
    paper_id: int,
    body: schemas.AnnotationCreate,
    db: Session = Depends(get_db),
):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    ann = models.Annotation(
        paper_id=paper_id,
        ann_type=body.ann_type.value,
        content=body.content,
        selected_text=body.selected_text,
        page_number=body.page_number,
        color=body.color or "yellow",
    )
    db.add(ann)
    db.commit()
    db.refresh(ann)
    return ann


@router.put(
    "/{paper_id}/annotations/{annotation_id}",
    response_model=schemas.AnnotationResponse,
    summary="更新标注",
)
def update_annotation(
    paper_id: int,
    annotation_id: int,
    body: schemas.AnnotationUpdate,
    db: Session = Depends(get_db),
):
    ann = (
        db.query(models.Annotation)
        .filter(models.Annotation.id == annotation_id, models.Annotation.paper_id == paper_id)
        .first()
    )
    if not ann:
        raise HTTPException(status_code=404, detail="Annotation not found")

    if body.content is not None:
        ann.content = body.content
    if body.color is not None:
        ann.color = body.color
    if body.is_resolved is not None:
        ann.is_resolved = body.is_resolved

    db.commit()
    db.refresh(ann)
    return ann


@router.delete(
    "/{paper_id}/annotations/{annotation_id}",
    summary="删除标注",
)
def delete_annotation(
    paper_id: int,
    annotation_id: int,
    db: Session = Depends(get_db),
):
    ann = (
        db.query(models.Annotation)
        .filter(models.Annotation.id == annotation_id, models.Annotation.paper_id == paper_id)
        .first()
    )
    if not ann:
        raise HTTPException(status_code=404, detail="Annotation not found")

    db.delete(ann)
    db.commit()
    return {"success": True}
