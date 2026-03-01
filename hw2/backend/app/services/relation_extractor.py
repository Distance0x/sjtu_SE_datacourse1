"""关系抽取服务"""
from typing import List, Dict, Any
import uuid
from app.models.graph_models import RelationType


class RelationExtractor:
    """关系抽取服务类"""
    
    async def extract_relations(self, entities: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        从实体中提取关系
        
        Args:
            entities: 提取的实体信息
            
        Returns:
            关系列表
        """
        relations = []
        
        person = entities.get("person", {})
        education_list = entities.get("education", [])
        work_list = entities.get("work_experience", [])
        skills = entities.get("skills", [])
        projects = entities.get("projects", [])
        
        person_id = person.get("id")
        
        if not person_id:
            return relations
        
        # Person - HAS_EDUCATION -> Education
        for edu in education_list:
            relations.append({
                "id": str(uuid.uuid4()),
                "type": RelationType.HAS_EDUCATION.value,
                "from_id": person_id,
                "from_type": "Person",
                "to_id": edu["id"],
                "to_type": "Education",
                "properties": {}
            })
        
        # Person - HAS_EXPERIENCE -> WorkExperience
        for work in work_list:
            relations.append({
                "id": str(uuid.uuid4()),
                "type": RelationType.HAS_EXPERIENCE.value,
                "from_id": person_id,
                "from_type": "Person",
                "to_id": work["id"],
                "to_type": "WorkExperience",
                "properties": {}
            })
        
        # Person - HAS_SKILL -> Skill
        for skill in skills:
            relations.append({
                "id": str(uuid.uuid4()),
                "type": RelationType.HAS_SKILL.value,
                "from_id": person_id,
                "from_type": "Person",
                # 用技能名作为唯一键，便于共享同一 Skill 节点
                "to_id": skill["name"],
                "to_type": "Skill",
                "properties": {}
            })
        
        # Person - HAS_PROJECT -> Project
        for project in projects:
            relations.append({
                "id": str(uuid.uuid4()),
                "type": RelationType.HAS_PROJECT.value,
                "from_id": person_id,
                "from_type": "Person",
                "to_id": project["id"],
                "to_type": "Project",
                "properties": {}
            })
        
        return relations
