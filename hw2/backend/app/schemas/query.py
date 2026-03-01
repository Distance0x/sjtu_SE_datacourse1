"""查询请求/响应Schema"""
from pydantic import BaseModel
from typing import List, Optional, Dict, Any


class SkillQueryRequest(BaseModel):
    """技能查询请求"""
    required_skills: List[str]
    min_match: Optional[int] = None


class QueryResponse(BaseModel):
    """查询响应"""
    total_count: int
    results: List[Dict[str, Any]]


class CandidateFilterRequest(BaseModel):
    """综合候选人筛选请求"""

    skills: List[str] = []
    min_skill_match: int | None = None
    min_experience_count: int | None = None
    require_project: bool = False
