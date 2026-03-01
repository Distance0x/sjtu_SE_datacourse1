"""查询筛选API"""
from fastapi import APIRouter
from app.services.neo4j_service import Neo4jService
from app.schemas.query import SkillQueryRequest, QueryResponse, CandidateFilterRequest

router = APIRouter()


@router.post("/by-skills", response_model=QueryResponse)
async def query_by_skills(request: SkillQueryRequest):
    """
    按技能查询候选人
    
    Args:
        request: 技能查询请求
        
    Returns:
        查询结果
    """
    neo4j_service = Neo4jService()
    results = await neo4j_service.query_by_skills(
        skills=request.required_skills,
        min_match=request.min_match
    )
    
    return QueryResponse(
        total_count=len(results),
        results=results
    )


@router.get("/all-persons")
async def get_all_persons():
    """
    获取所有人员信息
    
    Returns:
        人员列表
    """
    neo4j_service = Neo4jService()
    
    # 简化查询：获取所有Person节点
    query = """
    MATCH (p:Person)
    OPTIONAL MATCH (p)-[:HAS_SKILL]->(s:Skill)
    OPTIONAL MATCH (p)-[:HAS_EDUCATION]->(e:Education)
    RETURN p, collect(DISTINCT s.name) as skills, collect(DISTINCT e.university) as universities
    LIMIT 100
    """
    
    results = []
    try:
        with neo4j_service.driver.session(database=neo4j_service.database) as session:
            result = session.run(query)
            for record in result:
                person_data = dict(record["p"])
                person_data["skills"] = [s for s in record["skills"] if s]
                person_data["universities"] = [u for u in record["universities"] if u]
                results.append(person_data)
    except Exception as e:
        print(f"查询失败: {e}")
    
    return {
        "total": len(results),
        "persons": results
    }


@router.post("/candidates", response_model=QueryResponse)
async def query_candidates(request: CandidateFilterRequest):
    """综合候选人筛选

    支持：
    - 技能列表 + 至少匹配 N 个技能
    - 至少 N 段工作/实习经历
    - 是否要求有项目经验
    """

    neo4j_service = Neo4jService()
    results = await neo4j_service.query_candidates_advanced(
        skills=request.skills,
        min_skill_match=request.min_skill_match,
        min_experience_count=request.min_experience_count,
        require_project=request.require_project,
    )

    return QueryResponse(total_count=len(results), results=results)
