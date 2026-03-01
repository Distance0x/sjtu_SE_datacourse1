"""统计分析Schema"""
from pydantic import BaseModel
from typing import Dict, List, Any


class NodeStatistics(BaseModel):
    """节点统计"""
    total_nodes: int
    by_type: Dict[str, int]


class RelationshipStatistics(BaseModel):
    """关系统计"""
    total_relationships: int
    by_type: Dict[str, int] | None = None


class StatisticsResponse(BaseModel):
    """统计响应"""
    nodes: NodeStatistics
    relationships: RelationshipStatistics
