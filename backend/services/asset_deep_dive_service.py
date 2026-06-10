"""图表/表格深度解析服务。

把已抽取的 Asset 进一步整理为可导出的表格、可入库的候选事实，
并给出基础质量标记，供论文详情页和 KG/RAG 使用。
"""
import csv
import io
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from backend import models
from backend.services.entity_normalizer import EntityNormalizer


METHOD_KEYS = ("method", "model", "approach", "algorithm", "ours", "baseline", "方法", "模型", "算法")
DATASET_KEYS = ("dataset", "benchmark", "task", "env", "environment", "数据集", "基准", "任务", "环境")
METRIC_KEYS = (
    "metric", "score", "accuracy", "acc", "f1", "bleu", "rouge", "map", "ap", "auc",
    "success", "rate", "performance", "指标", "分数", "准确", "成功率",
)


def _clean_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _as_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


class AssetDeepDiveService:
    """面向单个 Asset 的结构化解析、导出和 KG 候选事实生成。"""

    def __init__(self, db: Session):
        self.db = db
        self.normalizer = EntityNormalizer(db)

    @staticmethod
    def _load_json(raw: Optional[str]) -> Optional[Any]:
        if not raw:
            return None
        try:
            return json.loads(raw)
        except Exception:
            return None

    @staticmethod
    def _table_from_structured(raw: Optional[str]) -> Tuple[List[str], List[List[str]], str]:
        data = AssetDeepDiveService._load_json(raw)
        if not isinstance(data, dict):
            return [], [], ""

        headers = [_clean_text(x) for x in _as_list(data.get("headers"))]
        rows = []
        for row in _as_list(data.get("rows")):
            if isinstance(row, dict):
                rows.append([_clean_text(row.get(h, "")) for h in headers])
            elif isinstance(row, list):
                rows.append([_clean_text(x) for x in row])

        markdown = _clean_text(data.get("markdown", ""))
        if not headers and rows:
            width = max(len(r) for r in rows)
            headers = [f"Column {i + 1}" for i in range(width)]
        return headers, rows, markdown

    @staticmethod
    def _table_from_text(text: Optional[str]) -> Tuple[List[str], List[List[str]]]:
        lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
        parsed: List[List[str]] = []
        for line in lines:
            if line.startswith("|") and line.endswith("|"):
                cells = [c.strip() for c in line.strip("|").split("|")]
            elif "\t" in line:
                cells = [c.strip() for c in line.split("\t")]
            else:
                cells = [c.strip() for c in re.split(r"\s{2,}", line) if c.strip()]
            if len(cells) >= 2 and not all(re.fullmatch(r"[-: ]+", c) for c in cells):
                parsed.append(cells)

        if not parsed:
            return [], []
        headers = parsed[0]
        rows = parsed[1:]
        return headers, rows

    def extract_table(self, asset: models.Asset) -> Dict[str, Any]:
        headers, rows, markdown = self._table_from_structured(asset.structured_content_json)
        source = "structured"

        if not headers and not rows:
            headers, rows = self._table_from_text(asset.raw_text or asset.ocr_text)
            markdown = ""
            source = "raw_text"

        width = max([len(headers)] + [len(r) for r in rows] + [0])
        if width and len(headers) < width:
            headers = headers + [f"Column {i + 1}" for i in range(len(headers), width)]
        normalized_rows = [row + [""] * (len(headers) - len(row)) for row in rows]

        return {
            "headers": headers,
            "rows": normalized_rows,
            "markdown": markdown,
            "source": source,
            "row_count": len(normalized_rows),
            "column_count": len(headers),
        }

    @staticmethod
    def table_to_csv(table: Dict[str, Any]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        headers = _as_list(table.get("headers"))
        if headers:
            writer.writerow(headers)
        for row in _as_list(table.get("rows")):
            writer.writerow(row)
        return output.getvalue()

    @staticmethod
    def _header_index(headers: List[str], candidates: Tuple[str, ...]) -> Optional[int]:
        lowered = [h.lower() for h in headers]
        for idx, header in enumerate(lowered):
            if any(key in header for key in candidates):
                return idx
        return None

    @staticmethod
    def _numeric_like(text: str) -> bool:
        return bool(re.search(r"-?\d+(?:\.\d+)?\s*%?", text or ""))

    def extract_result_facts(self, asset: models.Asset, table: Dict[str, Any]) -> List[Dict[str, Any]]:
        headers = [_clean_text(h) for h in _as_list(table.get("headers"))]
        rows = _as_list(table.get("rows"))
        if not headers or not rows:
            return []

        method_idx = self._header_index(headers, METHOD_KEYS)
        dataset_idx = self._header_index(headers, DATASET_KEYS)
        metric_idx = self._header_index(headers, METRIC_KEYS)

        facts: List[Dict[str, Any]] = []
        for row_index, row in enumerate(rows):
            values = [_clean_text(x) for x in _as_list(row)]
            if not any(values):
                continue

            method = values[method_idx] if method_idx is not None and method_idx < len(values) else ""
            dataset = values[dataset_idx] if dataset_idx is not None and dataset_idx < len(values) else ""

            metric_pairs: List[Tuple[str, str, int]] = []
            if metric_idx is not None and metric_idx < len(values):
                metric_pairs.append((headers[metric_idx], values[metric_idx], metric_idx))
            for idx, header in enumerate(headers):
                if idx >= len(values):
                    continue
                if idx in {method_idx, dataset_idx}:
                    continue
                if any(key in header.lower() for key in METRIC_KEYS) or self._numeric_like(values[idx]):
                    metric_pairs.append((header, values[idx], idx))

            seen = set()
            for metric, value, col_idx in metric_pairs:
                if not value or not self._numeric_like(value):
                    continue
                key = (method, dataset, metric, value)
                if key in seen:
                    continue
                seen.add(key)
                evidence = " | ".join(
                    f"{headers[i]}={values[i]}" for i in range(min(len(headers), len(values))) if values[i]
                )
                confidence = 0.8
                if not method:
                    confidence -= 0.15
                if not dataset:
                    confidence -= 0.1
                facts.append({
                    "method": method or "Unknown Method",
                    "dataset": dataset or "",
                    "metric": metric,
                    "value": value,
                    "row_index": row_index,
                    "column_index": col_idx,
                    "confidence": round(max(confidence, 0.45), 2),
                    "evidence": evidence[:1000],
                    "asset_id": asset.id,
                    "page": asset.page,
                })
        return facts[:80]

    def _figure_profile(self, asset: models.Asset) -> Dict[str, Any]:
        labels = self._load_json(asset.detected_labels_json)
        labels = labels if isinstance(labels, list) else []
        text = "\n".join(
            _clean_text(x)
            for x in [asset.caption, asset.visual_summary, asset.ocr_text, asset.raw_text]
            if x
        )
        lower = text.lower()

        role = asset.figure_role or "other"
        if role == "other":
            if any(k in lower for k in ("pipeline", "framework", "architecture", "module", "input", "output")):
                role = "architecture"
            elif any(k in lower for k in ("chart", "curve", "accuracy", "score", "result")):
                role = "chart"

        modules = []
        for token in labels + re.findall(r"\b[A-Z][A-Za-z0-9_-]{2,}\b", text):
            item = _clean_text(token)
            if item and item.lower() not in {"figure", "table", "input", "output"} and item not in modules:
                modules.append(item)

        inputs = re.findall(r"(?:input|输入)[:：]?\s*([A-Za-z0-9_\- /,]+)", text, flags=re.IGNORECASE)
        outputs = re.findall(r"(?:output|输出)[:：]?\s*([A-Za-z0-9_\- /,]+)", text, flags=re.IGNORECASE)
        return {
            "role": role,
            "modules": modules[:12],
            "inputs": [_clean_text(x) for x in inputs[:5]],
            "outputs": [_clean_text(x) for x in outputs[:5]],
        }

    def quality_flags(self, asset: models.Asset, table: Dict[str, Any], facts: List[Dict[str, Any]]) -> List[Dict[str, str]]:
        flags: List[Dict[str, str]] = []
        if asset.asset_type == "table":
            if not table.get("headers") and not table.get("rows"):
                flags.append({"code": "empty_table", "severity": "high", "message": "未解析到可用表格结构"})
            elif table.get("row_count", 0) <= 1:
                flags.append({"code": "small_table", "severity": "medium", "message": "表格行数过少，可能不是结果表"})
            if table.get("source") != "structured":
                flags.append({"code": "fallback_table_parse", "severity": "medium", "message": "当前表格来自 OCR/文本兜底解析"})
            if not facts:
                flags.append({"code": "no_result_fact", "severity": "low", "message": "未识别到 method/dataset/metric/score 结果事实"})
        else:
            if not asset.file_path:
                flags.append({"code": "missing_image_file", "severity": "high", "message": "图片文件缺失"})
            if not asset.visual_summary:
                flags.append({"code": "missing_vision_summary", "severity": "medium", "message": "尚未进行 Vision 分析"})
            if not asset.ocr_text:
                flags.append({"code": "missing_ocr_text", "severity": "low", "message": "尚未进行图中文字 OCR"})
            if not asset.caption:
                flags.append({"code": "missing_caption", "severity": "low", "message": "缺少图注，语义解析可信度会降低"})
        return flags

    def analyze_asset(self, asset: models.Asset) -> Dict[str, Any]:
        table = self.extract_table(asset) if asset.asset_type == "table" else {
            "headers": [], "rows": [], "row_count": 0, "column_count": 0, "source": "none"
        }
        facts = self.extract_result_facts(asset, table) if asset.asset_type == "table" else []
        figure_profile = self._figure_profile(asset) if asset.asset_type == "figure" else {}
        flags = self.quality_flags(asset, table, facts)
        return {
            "asset_id": asset.id,
            "paper_id": asset.paper_id,
            "asset_type": asset.asset_type,
            "table": table,
            "result_facts": facts,
            "figure_profile": figure_profile,
            "quality_flags": flags,
        }

    @staticmethod
    def _numeric_value(value: str) -> Tuple[Optional[str], Optional[str]]:
        match = re.search(r"(-?\d+(?:\.\d+)?)\s*(%)?", value or "")
        if not match:
            return None, None
        return match.group(1), match.group(2) or None

    def build_kg_facts(self, asset: models.Asset) -> Dict[str, Any]:
        analysis = self.analyze_asset(asset)
        facts = analysis.get("result_facts", [])
        if not facts:
            return {"asset_id": asset.id, "created_statements": 0, "statement_ids": [], "result_facts": []}

        self.normalizer.ensure_builtin_dictionary()
        statement_ids: List[int] = []
        for fact in facts:
            method_ent = self.normalizer.get_or_create_entity("Method", fact.get("method", "Unknown Method"))
            dataset_ent = self.normalizer.get_or_create_entity("Dataset", fact.get("dataset")) if fact.get("dataset") else None
            metric_ent = self.normalizer.get_or_create_entity("Metric", fact.get("metric", "Metric"))
            if not method_ent:
                continue

            ds_key = dataset_ent.canonical_name if dataset_ent else "unknown-dataset"
            mt_key = metric_ent.canonical_name if metric_ent else "unknown-metric"
            canonical = f"eval:{asset.paper_id}:{method_ent.canonical_name}:{ds_key}:{mt_key}:asset:{asset.id}:{fact.get('row_index')}"
            eval_ent = (
                self.db.query(models.KGEntity)
                .filter(models.KGEntity.entity_type == "Evaluation", models.KGEntity.canonical_name == canonical)
                .first()
            )
            qualifiers = {
                "method_entity_id": method_ent.id,
                "dataset_entity_id": dataset_ent.id if dataset_ent else None,
                "metric_entity_id": metric_ent.id if metric_ent else None,
                "asset_id": asset.id,
                "row_index": fact.get("row_index"),
                "source": "asset_deep_dive",
            }
            if not eval_ent:
                eval_ent = models.KGEntity(
                    entity_type="Evaluation",
                    display_name=f"{method_ent.display_name} on {dataset_ent.display_name if dataset_ent else 'unknown dataset'}",
                    canonical_name=canonical,
                    aliases=json.dumps([canonical], ensure_ascii=False),
                    meta_json=json.dumps(qualifiers, ensure_ascii=False),
                    version="v1",
                )
                self.db.add(eval_ent)
                self.db.flush()

            value_num, unit = self._numeric_value(fact.get("value", ""))
            existing = (
                self.db.query(models.KGStatement)
                .filter(
                    models.KGStatement.paper_id == asset.paper_id,
                    models.KGStatement.subject_entity_id == eval_ent.id,
                    models.KGStatement.predicate == "reports_result",
                    models.KGStatement.value_text == fact.get("value"),
                )
                .first()
            )
            if existing:
                statement_ids.append(existing.id)
                continue

            st = models.KGStatement(
                statement_type="result",
                subject_entity_id=eval_ent.id,
                predicate="reports_result",
                object_entity_id=metric_ent.id if metric_ent else None,
                value_num=value_num,
                value_text=fact.get("value"),
                unit=unit,
                qualifiers_json=json.dumps(qualifiers, ensure_ascii=False),
                paper_id=asset.paper_id,
                confidence=str(fact.get("confidence", 0.6)),
                status="candidate",
            )
            self.db.add(st)
            self.db.flush()
            self.db.add(models.KGEvidenceLink(
                statement_id=st.id,
                paper_id=asset.paper_id,
                asset_id=asset.id,
                page=asset.page,
                snippet=(fact.get("evidence") or asset.caption or "")[:1000],
                support_type=asset.asset_type or "table",
            ))
            statement_ids.append(st.id)

        self.db.commit()
        return {
            "asset_id": asset.id,
            "created_statements": len(statement_ids),
            "statement_ids": statement_ids,
            "result_facts": facts,
        }
