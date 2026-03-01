"""知识图谱构建、存储API"""
from fastapi import APIRouter, HTTPException
from pathlib import Path
from typing import Dict, Any

from app.services.ltp_service import ltp_service
from app.services.entity_extractor import EntityExtractor
from app.services.relation_extractor import RelationExtractor
from app.services.entity_resolution import EntityResolutionService
from app.services.neo4j_service import Neo4jService
from app.schemas.graph import GraphData
from app.core.config import settings

router = APIRouter()


@router.post("/build/{resume_id}")
async def build_knowledge_graph(resume_id: str):
    """
    构建知识图谱
    
    Args:
        resume_id: 简历ID
        
    Returns:
        构建结果
    """
    # 读取简历文本
    upload_dir = Path(settings.UPLOAD_DIR)
    text_file = upload_dir / f"{resume_id}.txt"
    
    if not text_file.exists():
        raise HTTPException(status_code=404, detail="简历不存在")
    
    with open(text_file, "r", encoding="utf-8") as f:
        text = f.read()
    
    # LTP分析
    ltp_result = await ltp_service.analyze_text(text)
    
    # 提取实体
    entity_extractor = EntityExtractor()
    entities = await entity_extractor.extract_entities(text, ltp_result)
    
    # 实体消歧与共指消解
    neo4j_service = Neo4jService()
    resolution_service = EntityResolutionService(neo4j_service)
    
    # 从数据库获取已存在的实体（用于消歧）
    existing_entities = await neo4j_service.get_existing_entities()
    
    # 执行消歧
    resolved_entities = await resolution_service.resolve_entities(entities, existing_entities)
    
    # 提取关系
    relation_extractor = RelationExtractor()
    relations = await relation_extractor.extract_relations(resolved_entities)
    
    # 保存结果
    import json
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    
    result_file = data_dir / f"{resume_id}_graph.json"
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump({
            "entities": resolved_entities,
            "relations": relations,
            "ltp_result": {
                "word_count": len(ltp_result.get("words", [])),
                "ner_count": len(ltp_result.get("ner", []))
            }
        }, f, ensure_ascii=False, indent=2)
    
    return {
        "resume_id": resume_id,
        "status": "completed",
        "entities": resolved_entities,
        "relations": relations,
        "statistics": {
            "entity_count": sum(len(v) if isinstance(v, list) else 1 for v in resolved_entities.values()),
            "relation_count": len(relations)
        }
    }


@router.post("/store/{resume_id}")
async def store_to_neo4j(resume_id: str):
    """
    存储到Neo4j
    
    Args:
        resume_id: 简历ID
        
    Returns:
        存储结果
    """
    # 读取构建的图谱数据
    data_dir = Path("data")
    result_file = data_dir / f"{resume_id}_graph.json"
    
    if not result_file.exists():
        raise HTTPException(status_code=404, detail="请先构建知识图谱")
    
    import json
    with open(result_file, "r", encoding="utf-8") as f:
        graph_data = json.load(f)
    
    entities = graph_data["entities"]
    relations = graph_data["relations"]
    
    neo4j_service = Neo4jService()
    
    # 创建节点
    success_count = 0
    
    # 创建Person节点
    if entities.get("person"):
        if await neo4j_service.create_person_node(entities["person"]):
            success_count += 1
    
    # 创建Education节点
    for edu in entities.get("education", []):
        if await neo4j_service.create_education_node(edu):
            success_count += 1
    
    # 创建WorkExperience节点
    for work in entities.get("work_experience", []):
        if await neo4j_service.create_work_experience_node(work):
            success_count += 1
    
    # 创建Skill节点
    for skill in entities.get("skills", []):
        if await neo4j_service.create_skill_node(skill):
            success_count += 1
    
    # 创建Project节点
    for project in entities.get("projects", []):
        if await neo4j_service.create_project_node(project):
            success_count += 1
    
    # 创建关系
    rel_count = 0
    for relation in relations:
        if await neo4j_service.create_relationship(relation):
            rel_count += 1
    
    return {
        "resume_id": resume_id,
        "status": "stored",
        "nodes_created": success_count,
        "relationships_created": rel_count
    }


@router.get("/all", response_model=GraphData)
async def get_all_graph_data():
    """
    获取所有图谱数据
    
    Returns:
        图谱数据
    """
    neo4j_service = Neo4jService()
    graph_data = await neo4j_service.get_all_graph_data()
    return graph_data


@router.get("/skills")
async def get_all_skills():
    """
    获取所有技能列表
    
    Returns:
        所有Skill节点的名称列表（去重排序）
    """
    neo4j_service = Neo4jService()
    skills = await neo4j_service.get_all_skills()
    return {"skills": sorted(list(set(skills)))}


@router.get("/{resume_id}")
async def get_resume_graph(resume_id: str):
    """
    获取指定简历的图谱数据
    
    Args:
        resume_id: 简历ID
        
    Returns:
        图谱数据
    """
    data_dir = Path("data")
    result_file = data_dir / f"{resume_id}_graph.json"
    
    if not result_file.exists():
        raise HTTPException(status_code=404, detail="图谱数据不存在")
    
    import json
    with open(result_file, "r", encoding="utf-8") as f:
        graph_data = json.load(f)
    
    return graph_data


@router.delete("/clear")
async def clear_graph():
    """清空所有图谱数据"""
    neo4j_service = Neo4jService()
    success = await neo4j_service.clear_all()
    
    if success:
        return {"message": "图谱数据已清空"}
    else:
        raise HTTPException(status_code=500, detail="清空失败")
