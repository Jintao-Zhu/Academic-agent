# 文件位置：backend/api/translate_router.py
"""翻译接口：利用 LLM 翻译文本。"""
import logging
from fastapi import APIRouter, HTTPException

from backend import schemas

logger = logging.getLogger("structura.translate")

router = APIRouter(prefix="/api", tags=["Translate (翻译)"])

LANG_NAMES = {
    "zh": "中文",
    "en": "English",
    "ja": "日本語",
    "ko": "한국어",
    "de": "Deutsch",
    "fr": "Français",
    "es": "Español",
    "ru": "Русский",
}


@router.post(
    "/translate",
    response_model=schemas.TranslateResponse,
    summary="翻译文本",
    description="利用 LLM 将文本翻译为目标语言。",
)
def translate_text(body: schemas.TranslateRequest):
    from backend.services.llm_client import LLMClient

    if not body.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    if len(body.text) > 10000:
        raise HTTPException(status_code=400, detail="Text too long (max 10000 chars)")

    client = LLMClient()
    if client.provider == "mock":
        raise HTTPException(
            status_code=503,
            detail="翻译功能需要配置真实的 LLM（如 Qwen），请在设置页面配置。",
        )

    target_name = LANG_NAMES.get(body.target_lang, body.target_lang)
    source_hint = ""
    if body.source_lang:
        source_name = LANG_NAMES.get(body.source_lang, body.source_lang)
        source_hint = f"The source language is {source_name}. "

    messages = [
        {
            "role": "system",
            "content": (
                "You are a professional academic translator. "
                "Translate the given text accurately while preserving academic terminology, "
                "formulas, and proper nouns. Output ONLY the translated text, nothing else."
            ),
        },
        {
            "role": "user",
            "content": (
                f"{source_hint}Translate the following text into {target_name}:\n\n"
                f"{body.text}"
            ),
        },
    ]

    try:
        translated = client._call_llm(messages)
        return schemas.TranslateResponse(
            original=body.text,
            translated=translated.strip(),
            source_lang=body.source_lang or "auto",
            target_lang=body.target_lang,
        )
    except Exception as e:
        logger.error(f"Translation failed: {e}")
        raise HTTPException(status_code=500, detail=f"翻译失败: {str(e)}")
