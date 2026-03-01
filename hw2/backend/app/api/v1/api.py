"""API v1路由集合"""
from fastapi import APIRouter
from app.api.v1.endpoints import resume, knowledge_graph, analysis, query, llm

api_router = APIRouter()

# 注册各个端点路由
api_router.include_router(resume.router, prefix="/resume", tags=["简历管理"])
api_router.include_router(knowledge_graph.router, prefix="/knowledge-graph", tags=["知识图谱"])
api_router.include_router(analysis.router, prefix="/analysis", tags=["统计分析"])
api_router.include_router(query.router, prefix="/query", tags=["查询筛选"])
api_router.include_router(llm.router, prefix="/llm", tags=["大模型服务"])
