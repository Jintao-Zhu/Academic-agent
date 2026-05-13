"""会话状态服务：维护任务类型、活跃论文/实体与输出约束。"""
import json
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend import models


class SessionStateService:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create_session_state(self, session_id: str, project_id: int) -> models.SessionState:
        row = (
            self.db.query(models.SessionState)
            .filter(
                models.SessionState.session_id == session_id,
                models.SessionState.project_id == project_id,
            )
            .first()
        )
        if row:
            return row

        row = models.SessionState(
            session_id=session_id,
            project_id=project_id,
            current_task_type=models.SessionTaskType.qa,
            active_paper_ids=json.dumps([], ensure_ascii=False),
            active_entities=json.dumps({}, ensure_ascii=False),
            output_mode="paragraph",
            language="zh",
            constraints_json=json.dumps({}, ensure_ascii=False),
            latest_user_goal="",
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def update_session_state(
        self,
        session_id: str,
        project_id: int,
        current_task_type: Optional[str] = None,
        active_paper_ids: Optional[list] = None,
        active_entities: Optional[dict] = None,
        output_mode: Optional[str] = None,
        language: Optional[str] = None,
        constraints: Optional[dict] = None,
        latest_user_goal: Optional[str] = None,
    ) -> models.SessionState:
        row = self.get_or_create_session_state(session_id=session_id, project_id=project_id)

        if current_task_type:
            row.current_task_type = models.SessionTaskType(current_task_type)
        if active_paper_ids is not None:
            row.active_paper_ids = json.dumps(active_paper_ids, ensure_ascii=False)
        if active_entities is not None:
            row.active_entities = json.dumps(active_entities, ensure_ascii=False)
        if output_mode:
            row.output_mode = output_mode
        if language:
            row.language = language
        if constraints is not None:
            row.constraints_json = json.dumps(constraints, ensure_ascii=False)
        if latest_user_goal is not None:
            row.latest_user_goal = latest_user_goal

        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def apply_state_delta(self, session_id: str, project_id: int, delta: Dict[str, Any]) -> models.SessionState:
        row = self.get_or_create_session_state(session_id=session_id, project_id=project_id)

        if delta.get("current_task_type"):
            row.current_task_type = models.SessionTaskType(delta["current_task_type"])

        if "active_paper_ids" in delta and delta["active_paper_ids"] is not None:
            row.active_paper_ids = json.dumps(delta["active_paper_ids"], ensure_ascii=False)

        if "active_entities" in delta and delta["active_entities"] is not None:
            current_entities = _safe_load_json(row.active_entities, {})
            current_entities.update(delta["active_entities"])
            row.active_entities = json.dumps(current_entities, ensure_ascii=False)

        if delta.get("output_mode"):
            row.output_mode = delta["output_mode"]

        if delta.get("language"):
            row.language = delta["language"]

        if "constraints" in delta and delta["constraints"] is not None:
            current_constraints = _safe_load_json(row.constraints_json, {})
            current_constraints.update(delta["constraints"])
            row.constraints_json = json.dumps(current_constraints, ensure_ascii=False)

        if delta.get("latest_user_goal"):
            row.latest_user_goal = delta["latest_user_goal"]

        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row



def _safe_load_json(raw: Optional[str], default: Any):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default
