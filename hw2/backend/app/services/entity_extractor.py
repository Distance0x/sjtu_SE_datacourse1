"""实体信息提取服务"""
from __future__ import annotations

import logging
import re
import uuid
from typing import Any, Dict, List, Optional

from app.services.llm_service import llm_service


EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_PATTERN = re.compile(r"1[3-9]\d{9}")

RESUME_PROMPT = (
    "You are an expert resume parser. Read the resume text and return strictly formatted JSON "
    "containing the candidate's personal info, education experiences, work experiences, and "
    "project experiences. For every field that is not mentioned, output null (or empty arrays "
    "for collections). Use ISO-like date strings when possible and keep arrays even when empty."
)
RESUME_SCHEMA = (
    '{"person":{"name":"string|null","email":"string|null","phone":"string|null","gender":"string|null"},'
    '"education":[{"university":"string|null","degree":"string|null","major":"string|null","start_date":"string|null","end_date":"string|null"}],' 
    '"work_experience":[{"company":"string|null","position":"string|null","start_date":"string|null","end_date":"string|null","description":"string|null"}],' 
    '"projects":[{"name":"string|null","description":"string|null","role":"string|null","tech_stack":["string"]}]}'
)


class EntityExtractor:
    """实体提取服务类"""

    def __init__(self) -> None:
        self.logger = logging.getLogger(__name__)
        self.llm_service = llm_service

        self.skill_keywords = [
            "Python", "Java", "C++", "JavaScript", "Golang", "Rust", "R Programming",
            "HTML", "CSS", "React", "Vue", "Angular", "Django", "Flask", "Spring", "Spring Boot", "SpringBoot", "Laravel",
            "MySQL", "PostgreSQL", "MongoDB", "Redis", "Neo4j", "SQL",
            "Pandas", "NumPy", "Matplotlib", "PyTorch", "TensorFlow", "OpenCV", "PySpark", "Kubeflow", "MATLAB",
            "BeautifulSoup", "NLTK", "SpaCy", "FastText", "YOLO",
            "Docker", "Kubernetes", "Git", "Linux", "AWS", "Azure", "Azure Databricks", "PowerBI", "Tableau", "SAP", "ERP",
            "Machine Learning", "Deep Learning", "Computer Vision", "Natural Language Processing", "Artificial Intelligence",
            "Data Science", "Data Analysis", "Data Manipulation", "Data Mining", "Predictive Analysis", "Predictive Modeling", "Business Intelligence",
            "Text Analytics", "Object Oriented Programming", "Dataset Management", "Requirements Gathering", "Process Improvement", "Continuous Improvement",
            "UI/UX", "UI/UX Development", "OCR", "Object Detection",
            "Quality Control", "Quality Assurance", "Kaizen", "FMEA", "Poka-Yoke", "Safety Management", "HSE", "NEBOSH",
            "PLC", "SCADA", "HVAC", "Substation", "Transmission Lines", "Power Systems", "MEP",
            "AutoCAD", "SolidWorks", "Creo", "Excel", "PowerPoint", "Word", "MS Office", "MS Project", "Pivot Table", "VLOOKUP", "Tally",
            "Project Management", "Project Planning", "Site Supervision", "Site Execution", "Quantity Surveying", "BOQ",
            "Installation", "Commissioning", "Testing", "Troubleshooting", "Maintenance", "Preventive Maintenance", "Electrical Maintenance", "Facility Management",
            "Civil Engineering", "Mechanical Engineering",
            "Inventory Management", "Logistics", "Procurement", "HR Management", "Administration",
        ]

    async def extract_entities(self, text: str, ltp_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        提取简历中的实体信息
        
        Args:
            text: 简历文本
            ltp_result: LTP分析结果
            
        Returns:
            提取的实体信息
        """
        llm_payload = await self._llm_extract_all(text)
        entities = {
            "person": await self._extract_person_info(text, llm_payload.get("person") if isinstance(llm_payload, dict) else None),
            "education": await self._extract_education(text, llm_payload.get("education") if isinstance(llm_payload, dict) else None),
            "work_experience": await self._extract_work_experience(text, llm_payload.get("work_experience") if isinstance(llm_payload, dict) else None),
            "skills": await self._extract_skills(text, ltp_result),
            "projects": await self._extract_projects(text, llm_payload.get("projects") if isinstance(llm_payload, dict) else None)
        }
        
        return entities
    
    async def _extract_person_info(self, text: str, llm_person: Any) -> Dict[str, Any]:
        """提取个人信息"""
        person = {
            "id": str(uuid.uuid4()),
            "name": None,
            "email": None,
            "phone": None,
            "gender": None
        }

        if isinstance(llm_person, dict):
            for field in ("name", "email", "phone", "gender"):
                value = llm_person.get(field)
                person[field] = value if value not in ("", None) else None

        if not person["name"]:
            person["name"] = self._extract_name_from_header(text)

        self._apply_contact_fallbacks(person, text)
        return person
    
    async def _extract_education(self, text: str, llm_education: Any) -> List[Dict[str, Any]]:
        """提取教育背景"""
        education_list: List[Dict[str, Any]] = []

        entries = self._ensure_dict_list(llm_education)

        for entry in entries:
            education_list.append({
                "id": str(uuid.uuid4()),
                "university": entry.get("university"),
                "degree": entry.get("degree"),
                "major": entry.get("major"),
                "start_date": entry.get("start_date"),
                "end_date": entry.get("end_date")
            })

        return education_list
    
    async def _extract_work_experience(self, text: str, llm_work: Any) -> List[Dict[str, Any]]:
        """提取工作经验"""
        work_list: List[Dict[str, Any]] = []

        entries = self._ensure_dict_list(llm_work)

        for entry in entries:
            work_list.append({
                "id": str(uuid.uuid4()),
                "company": entry.get("company"),
                "position": entry.get("position"),
                "start_date": entry.get("start_date"),
                "end_date": entry.get("end_date"),
                "description": entry.get("description")
            })

        return work_list
    
    async def _extract_skills(self, text: str, ltp_result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """提取技能"""
        skills = []
        found_skills = set()
        
        # 从关键词库匹配
        for skill_kw in self.skill_keywords:
            if skill_kw in text or skill_kw.lower() in text.lower():
                found_skills.add(skill_kw)
        
        # 从LTP词性标注中提取名词（可能是技能）
        if "words" in ltp_result and "pos" in ltp_result:
            for word, pos in zip(ltp_result["words"], ltp_result["pos"]):
                if pos.startswith("n") and len(word) > 1:  # 名词
                    # 判断是否是技术相关词汇
                    if any(kw in word for kw in ["技术", "框架", "语言", "工具"]):
                        found_skills.add(word)
        
        for skill_name in found_skills:
            skills.append({
                "id": str(uuid.uuid4()),
                "name": skill_name,
                "category": self._categorize_skill(skill_name),
                "level": None
            })
        
        return skills
    
    def _categorize_skill(self, skill_name: str) -> str:
        """技能分类"""
        name = skill_name.strip()

        languages = {
            "Python", "Java", "C", "C++", "JavaScript", "Go", "Rust", "HTML", "CSS", "R", "R Programming"
        }
        frameworks = {
            "React", "Vue", "Angular", "Django", "Flask", "Spring", "Spring Boot", "SpringBoot", "Laravel"
        }
        databases = {
            "MySQL", "PostgreSQL", "MongoDB", "Redis", "Neo4j", "SQL"
        }
        data_libs = {
            "Pandas", "NumPy", "Matplotlib", "PyTorch", "TensorFlow", "OpenCV",
            "PySpark", "Kubeflow", "BeautifulSoup", "NLTK", "SpaCy", "FastText"
        }
        tools = {
            "Docker", "Kubernetes", "Git", "Linux", "AWS", "Azure", "Azure Databricks", "PowerBI", "Tableau",
            "SAP", "ERP", "AutoCAD", "SolidWorks", "Creo", "Excel", "PowerPoint", "Word", "MS Office", "MS Project",
            "Pivot Table", "VLOOKUP", "Tally", "PLC", "SCADA"
        }
        ml_domains = {
            "Machine Learning", "Deep Learning", "Computer Vision", "Natural Language Processing",
            "Data Science", "Data Analysis", "Data Mining", "Predictive Analysis", "Business Intelligence",
            "机器学习", "深度学习", "计算机视觉", "数据科学", "数据分析", "数据挖掘"
        }
        project_skills = {
            "Project Management", "Project Planning", "Site Supervision", "Site Execution",
            "Quantity Surveying", "BOQ", "Requirements Gathering"
        }
        operations_skills = {
            "Installation", "Commissioning", "Testing", "Troubleshooting", "Maintenance",
            "Preventive Maintenance", "Electrical Maintenance", "Facility Management"
        }
        quality_safety = {
            "Quality Control", "Quality Assurance", "Kaizen", "FMEA", "Poka-Yoke",
            "Safety Management", "HSE", "NEBOSH"
        }
        business_skills = {
            "Inventory Management", "Logistics", "Procurement", "HR Management", "Administration"
        }
        domain_skills = {
            "HVAC", "MEP", "Power Systems", "Substation", "Transmission Lines",
            "Civil Engineering", "Mechanical Engineering"
        }

        if name in languages:
            return "编程语言"
        if name in frameworks:
            return "框架"
        if name in databases:
            return "数据库"
        if name in tools:
            return "工具"
        if name in data_libs or name in ml_domains:
            return "数据智能"
        if name in project_skills:
            return "项目管理"
        if name in operations_skills:
            return "运维管理"
        if name in quality_safety:
            return "质量与安全"
        if name in business_skills:
            return "业务支持"
        if name in domain_skills:
            return "行业领域"
        return "其他"
    
    async def _extract_projects(self, text: str, llm_projects: Any) -> List[Dict[str, Any]]:
        """提取项目经验"""
        projects: List[Dict[str, Any]] = []

        entries = self._ensure_dict_list(llm_projects)

        for entry in entries:
            tech_stack = entry.get("tech_stack")
            if isinstance(tech_stack, str):
                tech_values = [tech_stack] if tech_stack else []
            elif isinstance(tech_stack, list):
                tech_values = [str(item) for item in tech_stack if isinstance(item, (str, int, float))]
            else:
                tech_values = []

            projects.append({
                "id": str(uuid.uuid4()),
                "name": entry.get("name"),
                "description": entry.get("description"),
                "role": entry.get("role"),
                "tech_stack": tech_values
            })

        return projects

    async def _llm_extract_all(self, text: str) -> Dict[str, Any]:
        """统一调用 LLM，返回包含全部段落的 JSON"""

        if not self.llm_service or not getattr(self.llm_service, "enabled", False):
            return {}

        try:
            return await self.llm_service.generate_json(
                text=text,
                prompt=RESUME_PROMPT,
                schema_hint=RESUME_SCHEMA
            )
        except Exception as exc:  # pragma: no cover - 防御性兜底
            self.logger.warning("LLM extraction failed: %s", exc)
            return {}

    def _extract_name_from_header(self, text: str) -> Optional[str]:
        lines = text.split('\n')
        for line in lines[:5]:
            candidate = line.strip()
            if 2 <= len(candidate) <= 10 and not any(char.isdigit() for char in candidate):
                return candidate
        return None

    def _apply_contact_fallbacks(self, person: Dict[str, Any], text: str) -> None:
        if not person.get("email"):
            match = EMAIL_PATTERN.search(text)
            if match:
                person["email"] = match.group()

        if not person.get("phone"):
            match = PHONE_PATTERN.search(text)
            if match:
                person["phone"] = match.group()

    @staticmethod
    def _ensure_dict_list(value: Any) -> List[Dict[str, Any]]:
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        if isinstance(value, dict):
            return [value]
        return []
