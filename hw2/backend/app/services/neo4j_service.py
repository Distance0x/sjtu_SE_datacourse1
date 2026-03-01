"""Neo4j数据库操作服务"""
from typing import List, Dict, Any
from app.core.neo4j_driver import neo4j_driver
from app.core.config import settings


class Neo4jService:
    """Neo4j数据库操作服务类"""
    
    def __init__(self):
        self.driver = neo4j_driver.get_driver()
        self.database = settings.NEO4J_DATABASE
    
    async def create_person_node(self, person: Dict[str, Any]) -> bool:
        """创建Person节点"""
        # 确保至少有一个显示名称（优先级：name > email前缀 > phone后四位 > Person-ID前8位）
        person_id = person.get("id", "")
        display_name = (
            person.get("name") or
            (person.get("email") and person["email"].split("@")[0]) or
            (person.get("phone") and f"用户-{person['phone'][-4:]}") or
            f"Person-{person_id[:8]}" if person_id else "Person"
        )
        
        query = """
        MERGE (p:Person {id: $id})
        SET p.name = $display_name,
            p.email = $email,
            p.phone = $phone,
            p.gender = $gender
        RETURN p
        """
        try:
            with self.driver.session(database=self.database) as session:
                params = {**person, "display_name": display_name}
                session.run(query, **params)
            return True
        except Exception as e:
            print(f"创建Person节点失败: {e}")
            return False
    
    async def create_education_node(self, education: Dict[str, Any]) -> bool:
        """创建Education节点"""
        query = """
        CREATE (e:Education {
            id: $id,
            university: $university,
            degree: $degree,
            major: $major,
            start_date: $start_date,
            end_date: $end_date
        })
        RETURN e
        """
        try:
            with self.driver.session(database=self.database) as session:
                session.run(query, **education)
            return True
        except Exception as e:
            print(f"创建Education节点失败: {e}")
            return False
    
    async def create_work_experience_node(self, work: Dict[str, Any]) -> bool:
        """创建WorkExperience节点"""
        query = """
        CREATE (w:WorkExperience {
            id: $id,
            company: $company,
            position: $position,
            start_date: $start_date,
            end_date: $end_date,
            description: $description
        })
        RETURN w
        """
        try:
            with self.driver.session(database=self.database) as session:
                session.run(query, **work)
            return True
        except Exception as e:
            print(f"创建WorkExperience节点失败: {e}")
            return False
    
    async def create_skill_node(self, skill: Dict[str, Any]) -> bool:
        """创建Skill节点（带去重）"""
        query = """
        MERGE (s:Skill {name: $name})
        ON CREATE SET s.id = $id, s.category = $category, s.level = $level
        ON MATCH SET s.id = coalesce(s.id, $id), s.category = coalesce(s.category, $category)
        RETURN s
        """
        try:
            with self.driver.session(database=self.database) as session:
                session.run(query, **skill)
            return True
        except Exception as e:
            print(f"创建Skill节点失败: {e}")
            return False
    
    async def create_project_node(self, project: Dict[str, Any]) -> bool:
        """创建Project节点"""
        query = """
        CREATE (p:Project {
            id: $id,
            name: $name,
            description: $description,
            role: $role
        })
        RETURN p
        """
        try:
            with self.driver.session(database=self.database) as session:
                session.run(query, **project)
            return True
        except Exception as e:
            print(f"创建Project节点失败: {e}")
            return False
    
    async def create_relationship(self, relation: Dict[str, Any]) -> bool:
        """创建关系"""
        # 对 Skill 节点按 name 匹配，其他节点按 id 匹配；使用 MERGE 防重复
        if relation['to_type'] == 'Skill':
            query = f"""
            MATCH (a:{relation['from_type']} {{id: $from_id}})
            MATCH (b:Skill {{name: $to_id}})
            MERGE (a)-[r:{relation['type']}]->(b)
            RETURN r
            """
        else:
            query = f"""
            MATCH (a:{relation['from_type']} {{id: $from_id}})
            MATCH (b:{relation['to_type']} {{id: $to_id}})
            MERGE (a)-[r:{relation['type']}]->(b)
            RETURN r
            """
        try:
            with self.driver.session(database=self.database) as session:
                session.run(query, from_id=relation["from_id"], to_id=relation["to_id"])
            return True
        except Exception as e:
            print(f"创建关系失败: {e}")
            return False
    
    async def get_all_graph_data(self) -> Dict[str, Any]:
        """获取所有图谱数据（包含所有节点，无论是否有边）"""
        nodes = []
        relationships = []
        node_ids = set()
        
        try:
            with self.driver.session(database=self.database) as session:
                # 1. 先获取所有节点（无论是否有关系）
                nodes_query = "MATCH (n) RETURN n LIMIT 1000"
                nodes_result = session.run(nodes_query)
                
                for record in nodes_result:
                    n_props = dict(record["n"])
                    n_id = n_props.get("id", str(record["n"].id))
                    
                    # 为Person节点添加默认显示名（如果没有name/email/phone）
                    if list(record["n"].labels)[0] == "Person":
                        if not n_props.get("name") and not n_props.get("email") and not n_props.get("phone"):
                            n_props["name"] = f"Person-{n_id[:8]}"
                    
                    if n_id not in node_ids:
                        node_ids.add(n_id)
                        nodes.append({
                            "id": n_id,
                            "type": list(record["n"].labels)[0],
                            "properties": n_props
                        })
                
                # 2. 再获取所有关系
                rels_query = "MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 1000"
                rels_result = session.run(rels_query)
                
                for record in rels_result:
                    # 获取from/to节点的id（确保与节点列表中的id一致）
                    n_props = dict(record["n"])
                    n_id = n_props.get("id", str(record["n"].id))
                    
                    m_props = dict(record["m"])
                    m_id = m_props.get("id", str(record["m"].id))
                    
                    relationships.append({
                        "id": str(record["r"].id),
                        "type": record["r"].type,
                        "from_node": n_id,
                        "to_node": m_id,
                        "properties": dict(record["r"])
                    })
            
            return {"nodes": nodes, "relationships": relationships}
        except Exception as e:
            print(f"获取图谱数据失败: {e}")
            return {"nodes": [], "relationships": []}
    
    async def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = {
            "total_nodes": 0,
            "total_relationships": 0,
            "by_type": {},
            "relationships_by_type": {}
        }
        
        try:
            with self.driver.session(database=self.database) as session:
                # 统计节点
                node_query = "MATCH (n) RETURN labels(n)[0] as type, count(n) as count"
                result = session.run(node_query)
                for record in result:
                    stats["by_type"][record["type"]] = record["count"]
                    stats["total_nodes"] += record["count"]
                
                # 统计关系总数
                rel_query = "MATCH ()-[r]->() RETURN count(r) as count"
                result = session.run(rel_query)
                for record in result:
                    stats["total_relationships"] = record["count"]

                # 按关系类型统计数量
                rel_type_query = "MATCH ()-[r]->() RETURN type(r) as type, count(r) as count"
                result = session.run(rel_type_query)
                for record in result:
                    stats["relationships_by_type"][record["type"]] = record["count"]
            
            return stats
        except Exception as e:
            print(f"获取统计信息失败: {e}")
            return stats
    
    async def query_by_skills(self, skills: List[str], min_match: int = None) -> List[Dict[str, Any]]:
        """按技能查询"""
        if min_match is None:
            min_match = len(skills)
        
        query = """
        MATCH (p:Person)-[:HAS_SKILL]->(s:Skill)
        WHERE s.name IN $skills
        WITH p, collect(DISTINCT s.name) as matched_skills
        WHERE size(matched_skills) >= $min_match
        OPTIONAL MATCH (p)-[:HAS_EXPERIENCE]->(w:WorkExperience)
        OPTIONAL MATCH (p)-[:HAS_EDUCATION]->(e:Education)
        RETURN p, matched_skills, collect(DISTINCT w) as experiences, collect(DISTINCT e) as education
        """
        
        results = []
        try:
            with self.driver.session(database=self.database) as session:
                result = session.run(query, skills=skills, min_match=min_match)
                for record in result:
                    results.append({
                        "person": dict(record["p"]),
                        "matched_skills": record["matched_skills"],
                        "experiences": [dict(w) for w in record["experiences"] if w],
                        "education": [dict(e) for e in record["education"] if e]
                    })
            return results
        except Exception as e:
            print(f"技能查询失败: {e}")
            return []

    async def query_candidates_advanced(
        self,
        skills: List[str],
        min_skill_match: int | None = None,
        min_experience_count: int | None = None,
        require_project: bool = False,
    ) -> List[Dict[str, Any]]:
        """多条件候选人筛选

        - skills: 技能列表，可为空
        - min_skill_match: 至少匹配多少个技能，默认为 len(skills) 或 0
        - min_experience_count: 至少需要多少段工作/实习经历
        - require_project: 是否必须有项目经验
        """

        skills = skills or []
        if min_skill_match is None:
            min_skill_match = len(skills) if skills else 0

        query = """
        MATCH (p:Person)
        OPTIONAL MATCH (p)-[:HAS_SKILL]->(s:Skill)
        OPTIONAL MATCH (p)-[:HAS_EXPERIENCE]->(w:WorkExperience)
        OPTIONAL MATCH (p)-[:HAS_EDUCATION]->(e:Education)
        OPTIONAL MATCH (p)-[:HAS_PROJECT]->(pr:Project)
        WITH p,
             collect(DISTINCT s) as skills,
             collect(DISTINCT w) as works,
             collect(DISTINCT e) as educations,
             collect(DISTINCT pr) as projects,
             [skill IN collect(DISTINCT s.name) WHERE skill IN $skills] as matched_skills
        WHERE ($min_skill_match = 0 OR size(matched_skills) >= $min_skill_match)
          AND ($min_experience_count IS NULL OR size(works) >= $min_experience_count)
          AND ($require_project = false OR size(projects) > 0)
        RETURN p, matched_skills, works, educations, projects
        """

        results: List[Dict[str, Any]] = []
        try:
            with self.driver.session(database=self.database) as session:
                records = session.run(
                    query,
                    skills=skills,
                    min_skill_match=min_skill_match,
                    min_experience_count=min_experience_count,
                    require_project=require_project,
                )
                for record in records:
                    person = dict(record["p"])
                    works = [dict(w) for w in record["works"] if w]
                    educations = [dict(e) for e in record["educations"] if e]
                    projects = [dict(pr) for pr in record["projects"] if pr]
                    results.append(
                        {
                            "person": person,
                            "matched_skills": record["matched_skills"],
                            "experiences": works,
                            "education": educations,
                            "projects": projects,
                        }
                    )
            return results
        except Exception as e:  # pragma: no cover - 运行时保护
            print(f"综合候选人查询失败: {e}")
            return []
    
    async def get_all_skills(self) -> List[str]:
        """
        获取所有技能名称
        
        Returns:
            技能名称列表
        """
        query = "MATCH (s:Skill) RETURN s.name AS name"
        try:
            with self.driver.session(database=self.database) as session:
                result = session.run(query)
                skills = [record["name"] for record in result if record["name"]]
                return skills
        except Exception as e:
            print(f"获取技能列表失败: {e}")
            return []
    
    async def clear_all(self) -> bool:
        """清空所有数据"""
        query = "MATCH (n) DETACH DELETE n"
        try:
            with self.driver.session(database=self.database) as session:
                session.run(query)
            return True
        except Exception as e:
            print(f"清空数据失败: {e}")
            return False
    
    async def get_existing_entities(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        获取数据库中已存在的实体（用于消歧）
        
        Returns:
            已存在的实体字典
        """
        existing = {
            "skills": [],
            "companies": [],
            "universities": []
        }
        
        try:
            with self.driver.session(database=self.database) as session:
                # 获取所有技能
                skill_query = "MATCH (s:Skill) RETURN s.name as name, s.id as id"
                skill_result = session.run(skill_query)
                existing["skills"] = [{"name": record["name"], "id": record["id"]} 
                                     for record in skill_result if record["name"]]
                
                # 获取所有公司
                company_query = "MATCH (w:WorkExperience) RETURN DISTINCT w.company as name"
                company_result = session.run(company_query)
                existing["companies"] = [{"name": record["name"]} 
                                        for record in company_result if record["name"]]
                
                # 获取所有学校
                uni_query = "MATCH (e:Education) RETURN DISTINCT e.university as name"
                uni_result = session.run(uni_query)
                existing["universities"] = [{"name": record["name"]} 
                                           for record in uni_result if record["name"]]
                
        except Exception as e:
            print(f"获取已存在实体失败: {e}")
        
        return existing
