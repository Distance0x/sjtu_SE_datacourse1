"""大模型管理API"""
from fastapi import APIRouter, HTTPException
from app.services.llm_service import llm_service
from app.schemas.llm import (
    LLMStatusResponse, 
    LLMConfigUpdate, 
    LLMToggleRequest,
    ResumeEvaluation
)
from app.core.config import settings

router = APIRouter()


@router.get("/status", response_model=LLMStatusResponse)
async def get_llm_status():
    """
    获取大模型服务状态
    
    Returns:
        服务状态信息
    """
    is_connected = False
    if llm_service.is_enabled():
        is_connected = await llm_service.test_connection()
    
    return LLMStatusResponse(
        enabled=llm_service.enabled,
        model=llm_service.model if llm_service.is_enabled() else None,
        api_base=llm_service.api_base if llm_service.is_enabled() else None,
        connected=is_connected
    )


@router.post("/toggle")
async def toggle_llm(request: LLMToggleRequest):
    """
    启用/禁用大模型服务
    
    Args:
        request: 启用/禁用请求
        
    Returns:
        操作结果
    """
    llm_service.enabled = request.enable
    
    return {
        "enabled": request.enable,
        "message": f"大模型服务已{'启用' if request.enable else '禁用'}"
    }


@router.put("/config")
async def update_llm_config(config: LLMConfigUpdate):
    """
    更新大模型配置
    
    Args:
        config: 配置更新信息
        
    Returns:
        操作结果
    """
    if config.api_base:
        llm_service.api_base = str(config.api_base)
    if config.api_key:
        llm_service.api_key = config.api_key
    if config.model:
        llm_service.model = config.model
    
    return {"message": "大模型配置更新成功"}


@router.post("/test")
async def test_llm_connection():
    """
    测试大模型连接
    
    Returns:
        测试结果
    """
    if not llm_service.is_enabled():
        raise HTTPException(status_code=400, detail="大模型服务未启用")
    
    is_connected = await llm_service.test_connection()
    
    if is_connected:
        return {"status": "success", "message": "连接成功"}
    else:
        raise HTTPException(status_code=500, detail="连接失败，请检查配置")


@router.post("/enhance-entities")
async def enhance_entity_extraction(resume_text: str):
    """
    使用大模型增强实体提取
    
    Args:
        resume_text: 简历文本
        
    Returns:
        增强后的实体
    """
    if not llm_service.is_enabled():
        raise HTTPException(status_code=400, detail="大模型服务未启用")
    
    try:
        entities = await llm_service.enhance_entity_extraction(resume_text, {})
        return {
            "enhanced": True,
            "entities": entities
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"实体提取失败: {str(e)}")


@router.post("/evaluate-resume", response_model=ResumeEvaluation)
async def evaluate_resume(resume_text: str, entities: dict):
    """
    使用大模型评估简历
    
    Args:
        resume_text: 简历文本
        entities: 提取的实体
        
    Returns:
        评估结果
    """
    if not llm_service.is_enabled():
        raise HTTPException(status_code=400, detail="大模型服务未启用")
    
    try:
        evaluation = await llm_service.evaluate_resume(resume_text, entities)
        return ResumeEvaluation(**evaluation)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"简历评估失败: {str(e)}")
