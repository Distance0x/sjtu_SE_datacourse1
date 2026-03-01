"""图谱相关Schema"""
from pydantic import BaseModel
from typing import List, Dict, Any, Optional


class Node(BaseModel):
    """图谱节点"""
    id: str
    type: str
    properties: Dict[str, Any]


class Relationship(BaseModel):
    """图谱关系"""
    id: str
    type: str
    from_node: str
    to_node: str
    properties: Optional[Dict[str, Any]] = None


class GraphData(BaseModel):
    """图谱数据"""
    nodes: List[Node]
    relationships: List[Relationship]
