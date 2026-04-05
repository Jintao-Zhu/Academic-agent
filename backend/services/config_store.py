"""LLM 配置持久化：读写 llm_settings.json，优先级高于环境变量。"""
import json
import logging
from pathlib import Path

logger = logging.getLogger("structura.config")

# 存放在项目根目录
CONFIG_PATH = Path(__file__).parent.parent.parent / "llm_settings.json"

DEFAULT_SETTINGS: dict = {
    "provider": "",
    "api_key": "",
    "base_url": "",
    "model": "qwen-plus",
    "vision_model": "",
    "timeout": 30,
}


def load_llm_settings() -> dict:
    """从 llm_settings.json 读取配置；文件不存在时返回默认值。"""
    if CONFIG_PATH.exists():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            return {**DEFAULT_SETTINGS, **raw}
        except Exception as exc:
            logger.warning("读取 llm_settings.json 失败: %s", exc)
    return DEFAULT_SETTINGS.copy()


def save_llm_settings(settings: dict) -> None:
    """将配置持久化到 llm_settings.json。"""
    to_save = {k: settings.get(k, DEFAULT_SETTINGS.get(k, "")) for k in DEFAULT_SETTINGS}
    CONFIG_PATH.write_text(json.dumps(to_save, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("LLM 配置已保存: provider=%s, model=%s", to_save["provider"], to_save["model"])
