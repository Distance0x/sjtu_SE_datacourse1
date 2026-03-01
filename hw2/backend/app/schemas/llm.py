"""大模型相关Schema"""
from pydantic import BaseModel, HttpUrl
from typing import Optional, List


class LLMStatusResponse(BaseModel):
    """大模型服务状态响应"""
    enabled: bool
    model: Optional[str] = None
    api_base: Optional[str] = None
    connected: bool = False


class LLMConfigUpdate(BaseModel):
    """大模型配置更新请求"""
    api_base: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None


class LLMToggleRequest(BaseModel):
    """启用/禁用大模型请求"""
    enable: bool


class LLMEnhancementResult(BaseModel):
    """大模型增强结果"""
    enhanced: bool
    original_data: dict
    enhanced_data: dict
    confidence: float


class ResumeEvaluation(BaseModel):
    """简历评估结果"""
    summary: str
    score: int
    strengths: List[str]
    improvements: List[str]
    keywords: List[str]
