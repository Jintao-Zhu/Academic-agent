"""设置管理接口：LLM 配置的读写与连通性测试。"""
from fastapi import APIRouter, HTTPException

from backend import schemas
from backend.services.config_store import load_llm_settings, save_llm_settings

router = APIRouter(prefix="/api/settings", tags=["Settings (系统设置)"])


def _mask_key(key: str) -> str:
    """将 API Key 脱敏：只显示前4位和后4位，中间用 * 填充。"""
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return key[:4] + "*" * (len(key) - 8) + key[-4:]


@router.get(
    "/llm",
    response_model=schemas.LLMSettingsResponse,
    summary="获取 LLM 配置",
    description="返回当前生效的 LLM 配置，API Key 已脱敏。",
)
def get_llm_settings():
    cfg = load_llm_settings()
    return schemas.LLMSettingsResponse(
        provider=cfg["provider"],
        api_key_masked=_mask_key(cfg["api_key"]),
        base_url=cfg["base_url"],
        model=cfg["model"],
        vision_model=cfg.get("vision_model", ""),
        timeout=cfg["timeout"],
        is_configured=bool(cfg["provider"] and cfg["provider"] != "mock" and cfg["api_key"]),
    )


@router.post(
    "/llm",
    response_model=schemas.LLMSettingsResponse,
    summary="保存 LLM 配置",
    description="持久化 LLM 配置到本地文件，立即对新请求生效，无需重启。",
)
def save_llm_settings_endpoint(payload: schemas.LLMSettingsRequest):
    existing = load_llm_settings()
    # 如果传入的 api_key 为空，保留已存储的旧密钥
    api_key = payload.api_key if payload.api_key.strip() else existing["api_key"]
    new_cfg = {
        "provider": payload.provider,
        "api_key": api_key,
        "base_url": payload.base_url,
        "model": payload.model,
        "vision_model": payload.vision_model,
        "timeout": payload.timeout,
    }
    save_llm_settings(new_cfg)
    return schemas.LLMSettingsResponse(
        provider=new_cfg["provider"],
        api_key_masked=_mask_key(new_cfg["api_key"]),
        base_url=new_cfg["base_url"],
        model=new_cfg["model"],
        vision_model=new_cfg["vision_model"],
        timeout=new_cfg["timeout"],
        is_configured=bool(new_cfg["provider"] and new_cfg["provider"] != "mock" and new_cfg["api_key"]),
    )


@router.post(
    "/llm/test",
    response_model=schemas.LLMTestResponse,
    summary="测试 LLM 连接",
    description="使用当前配置向模型发一条最小请求，验证 API Key 和网络连通性。",
)
def test_llm_connection():
    from backend.services.llm_client import LLMClient, _effective_config
    cfg = _effective_config()
    provider = cfg["provider"] or "mock"

    if provider == "mock":
        return schemas.LLMTestResponse(
            success=False,
            provider="mock",
            message="当前为 Mock 模式，请先在设置中配置真实的 API Key。",
        )

    try:
        from openai import OpenAI
        client = OpenAI(
            api_key=cfg["api_key"],
            base_url=cfg["base_url"] if cfg["base_url"] else None,
            timeout=10,
            max_retries=1,
        )
        resp = client.chat.completions.create(
            model=cfg["model"],
            messages=[{"role": "user", "content": "Reply with the single word: OK"}],
        )
        return schemas.LLMTestResponse(
            success=True,
            provider=provider,
            message=f"连接成功！模型回复：{resp.choices[0].message.content[:50]}",
        )
    except Exception as exc:
        return schemas.LLMTestResponse(
            success=False,
            provider=provider,
            message=f"连接失败：{str(exc)[:200]}",
        )
