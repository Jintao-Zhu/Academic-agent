import json
import re
from typing import Dict, Optional
from sqlalchemy.orm import Session

from backend import models


class EntityNormalizer:
    """实体归一器：先字典精确匹配，再规则化匹配。"""

    BUILTIN_RULES = {
        "Dataset": {
            "imagenet-1k": "ImageNet-1K",
            "ilsvrc2012": "ImageNet-1K",
            "imagenet": "ImageNet-1K",
            "cifar-10": "CIFAR-10",
            "cifar10": "CIFAR-10",
            "cifar-100": "CIFAR-100",
            "cifar100": "CIFAR-100",
            "mnist": "MNIST",
        },
        "Metric": {
            "top-1 acc": "Top-1 Accuracy",
            "top1 acc": "Top-1 Accuracy",
            "accuracy@1": "Top-1 Accuracy",
            "acc@1": "Top-1 Accuracy",
            "accuracy": "Accuracy",
            "f1": "F1",
            "bleu": "BLEU",
        },
    }

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _normalize_key(name: str) -> str:
        normalized = (name or "").strip().lower()
        normalized = normalized.replace("_", "-")
        normalized = re.sub(r"\s+", " ", normalized)
        normalized = normalized.replace(" - ", "-")
        return normalized

    @classmethod
    def _canonical_by_builtin(cls, entity_type: str, raw_name: str) -> Optional[str]:
        key = cls._normalize_key(raw_name)
        return cls.BUILTIN_RULES.get(entity_type, {}).get(key)

    def ensure_builtin_dictionary(self) -> None:
        """写入内置字典，重复执行幂等。"""
        for entity_type, mapping in self.BUILTIN_RULES.items():
            for alias, canonical in mapping.items():
                existing = (
                    self.db.query(models.KGCanonicalDictionary)
                    .filter(
                        models.KGCanonicalDictionary.entity_type == entity_type,
                        models.KGCanonicalDictionary.alias == alias,
                    )
                    .first()
                )
                if existing:
                    continue
                row = models.KGCanonicalDictionary(
                    entity_type=entity_type,
                    canonical_name=canonical,
                    alias=alias,
                    version="v1",
                    is_builtin=1,
                )
                self.db.add(row)
        self.db.commit()

    def normalize_entity(self, entity_type: str, raw_name: str) -> Dict:
        """返回 canonical 匹配结果；不确定时保守返回原文。"""
        raw = (raw_name or "").strip()
        if not raw:
            return {
                "entity_type": entity_type,
                "display_name": "",
                "canonical_name": "",
                "aliases": [],
                "matched_by": "empty",
            }

        alias_key = self._normalize_key(raw)

        # 1) 字典精确匹配
        dict_match = (
            self.db.query(models.KGCanonicalDictionary)
            .filter(
                models.KGCanonicalDictionary.entity_type == entity_type,
                models.KGCanonicalDictionary.alias == alias_key,
            )
            .first()
        )
        if dict_match:
            return {
                "entity_type": entity_type,
                "display_name": raw,
                "canonical_name": dict_match.canonical_name,
                "aliases": [raw],
                "matched_by": "dictionary",
            }

        # 2) 内置规则
        canonical = self._canonical_by_builtin(entity_type, raw)
        if canonical:
            existing = (
                self.db.query(models.KGCanonicalDictionary)
                .filter(
                    models.KGCanonicalDictionary.entity_type == entity_type,
                    models.KGCanonicalDictionary.alias == alias_key,
                )
                .first()
            )
            if not existing:
                self.db.add(models.KGCanonicalDictionary(
                    entity_type=entity_type,
                    canonical_name=canonical,
                    alias=alias_key,
                    version="v1",
                    is_builtin=1,
                ))
                self.db.commit()
            return {
                "entity_type": entity_type,
                "display_name": raw,
                "canonical_name": canonical,
                "aliases": [raw],
                "matched_by": "builtin",
            }

        # 3) 规则化兜底：保留原文显示，canonical 用规整大小写
        canonical_name = raw
        if entity_type in ["Dataset", "Metric"]:
            canonical_name = raw.replace("_", "-")
        elif entity_type == "Method":
            canonical_name = raw

        return {
            "entity_type": entity_type,
            "display_name": raw,
            "canonical_name": canonical_name,
            "aliases": [raw],
            "matched_by": "rule",
        }

    def get_or_create_entity(self, entity_type: str, raw_name: str, meta: Optional[dict] = None) -> Optional[models.KGEntity]:
        normalized = self.normalize_entity(entity_type, raw_name)
        if not normalized["canonical_name"]:
            return None

        row = (
            self.db.query(models.KGEntity)
            .filter(
                models.KGEntity.entity_type == entity_type,
                models.KGEntity.canonical_name == normalized["canonical_name"],
            )
            .first()
        )
        if row:
            alias_list = []
            if row.aliases:
                try:
                    alias_list = json.loads(row.aliases)
                except Exception:
                    alias_list = []
            for alias in normalized["aliases"]:
                if alias and alias not in alias_list:
                    alias_list.append(alias)
            row.aliases = json.dumps(alias_list, ensure_ascii=False)
            if meta:
                row.meta_json = json.dumps(meta, ensure_ascii=False)
            self.db.add(row)
            self.db.flush()
            return row

        row = models.KGEntity(
            entity_type=entity_type,
            display_name=normalized["display_name"],
            canonical_name=normalized["canonical_name"],
            aliases=json.dumps(normalized["aliases"], ensure_ascii=False),
            meta_json=json.dumps(meta or {}, ensure_ascii=False),
            version="v1",
        )
        self.db.add(row)
        self.db.flush()
        return row
