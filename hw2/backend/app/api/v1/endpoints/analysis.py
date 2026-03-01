"""统计分析API"""
from fastapi import APIRouter
from app.services.neo4j_service import Neo4jService
from app.services.entity_resolution import EntityResolutionService
from app.schemas.analysis import StatisticsResponse, NodeStatistics, RelationshipStatistics

router = APIRouter()


@router.get("/statistics", response_model=StatisticsResponse)
async def get_statistics():
    """
    获取图谱统计信息
    
    Returns:
        统计数据
    """
    neo4j_service = Neo4jService()
    stats = await neo4j_service.get_statistics()
    
    return StatisticsResponse(
        nodes=NodeStatistics(
            total_nodes=stats.get("total_nodes", 0),
            by_type=stats.get("by_type", {})
        ),
        relationships=RelationshipStatistics(
            total_relationships=stats.get("total_relationships", 0),
            by_type=stats.get("relationships_by_type", {}) or None
        )
    )


@router.get("/entity-distribution")
async def get_entity_distribution():
    """
    获取实体分布
    
    Returns:
        实体分布数据
    """
    neo4j_service = Neo4jService()
    stats = await neo4j_service.get_statistics()

    # 默认按具体节点标签分布
    by_type = stats.get("by_type", {})

    # 也可以扩展出按大类聚合的视图，这里先保留原始标签分布
    distribution = [
        {"type": entity_type, "count": count}
        for entity_type, count in by_type.items()
    ]

    return {
        "distribution": distribution,
        "total": stats.get("total_nodes", 0)
    }


@router.get("/disambiguation-report")
async def get_disambiguation_report():
    """
    获取实体消歧报告
    
    Returns:
        消歧统计信息
    """
    neo4j_service = Neo4jService()
    resolution_service = EntityResolutionService(neo4j_service)
    
    report = await resolution_service.get_disambiguation_report()
    runtime_total = report.get("runtime_total_disambiguated", report.get("total_disambiguated", 0))
    runtime_details = report.get("details", [])

    # 从Neo4j查询有original_names的技能节点
    query = """
    MATCH (s:Skill)
    WHERE s.original_names IS NOT NULL
    RETURN s.name as standard_name, s.original_names as original_names
    """
    
    try:
        with neo4j_service.driver.session(database=neo4j_service.database) as session:
            result = session.run(query)
            details = []
            for record in result:
                details.append({
                    "type": "Skill",
                    "standard_name": record["standard_name"],
                    "original_names": record["original_names"],
                    "merged_count": len(record["original_names"])
                })
            
            graph_total = len(details)
            report["graph_total_disambiguated"] = graph_total
            report["graph_details"] = details
            report["details"] = (runtime_details or []) + details
            report["total_disambiguated"] = runtime_total + graph_total
    except Exception as e:
        print(f"获取消歧报告失败: {e}")
    if "graph_total_disambiguated" not in report:
        report["graph_total_disambiguated"] = 0
        report.setdefault("graph_details", [])
        report.setdefault("details", runtime_details or [])
        report["total_disambiguated"] = runtime_total
    
    return report
