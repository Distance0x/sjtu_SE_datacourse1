"""实体消歧与共指消解服务"""
from typing import List, Dict, Any, Optional, Set
from Levenshtein import distance as levenshtein_distance
import logging
import re
import threading


PLACEHOLDER_VALUE = "简历未填写"


class DisambiguationMetrics:
    """简单的线程安全计数器，用于记录运行时消歧效果"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: Dict[str, int] = {
            "persons_removed": 0,
            "skills_deduped": 0,
            "work_experience_filtered": 0,
            "education_filtered": 0,
            "projects_filtered": 0,
        }

    def increment(self, key: str, value: int = 1) -> None:
        if value <= 0:
            return
        with self._lock:
            self._counters[key] = self._counters.get(key, 0) + value

    def snapshot(self) -> Dict[str, int]:
        with self._lock:
            return dict(self._counters)

    def total(self) -> int:
        return sum(self.snapshot().values())


_runtime_disambiguation_metrics = DisambiguationMetrics()


class DisambiguationStore:
    """运行期消歧详情暂存器（内存驻留）"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._data: Dict[str, Dict[str, Dict[str, Any]]] = {}

    def record(self, entity_type: str, standard_name: str, original_name: str) -> None:
        entity_type = entity_type or "Unknown"
        standard_name = standard_name or "Unknown"
        original_name = original_name or "Unknown"
        with self._lock:
            type_bucket = self._data.setdefault(entity_type, {})
            entry = type_bucket.setdefault(
                standard_name,
                {
                    "type": entity_type,
                    "standard_name": standard_name,
                    "original_names": set(),
                    "occurrences": 0,
                },
            )
            entry["occurrences"] += 1
            if original_name:
                entry["original_names"].add(original_name)

    def snapshot(self) -> List[Dict[str, Any]]:
        with self._lock:
            result: List[Dict[str, Any]] = []
            for type_bucket in self._data.values():
                for entry in type_bucket.values():
                    names = sorted(entry["original_names"]) if entry["original_names"] else []
                    result.append(
                        {
                            "type": entry["type"],
                            "standard_name": entry["standard_name"],
                            "original_names": names,
                            "merged_count": entry["occurrences"],
                            "source": "runtime",
                        }
                    )
            return result


_runtime_disambiguation_store = DisambiguationStore()


class EntityResolutionService:
    """实体消歧与共指消解服务类"""
    
    def __init__(self, neo4j_service=None):
        self.neo4j_service = neo4j_service
        self.similarity_threshold = 0.85  # 相似度阈值
        self.logger = logging.getLogger(__name__)
        self.experience_similarity_threshold = 0.4
        self.metrics = _runtime_disambiguation_metrics
        self.store = _runtime_disambiguation_store
    
    async def resolve_entities(
        self, 
        entities: Dict[str, Any],
        existing_entities: Optional[Dict[str, List[Dict]]] = None
    ) -> Dict[str, Any]:
        """
        实体消歧主函数
        
        Args:
            entities: 新提取的实体
            existing_entities: 已存在的实体（从数据库查询）
            
        Returns:
            消歧后的实体
        """
        resolved = {}
        
        # 处理人员实体（主体）
        if "person" in entities:
            resolved["person"] = await self._resolve_person(
                entities["person"],
                entities,
                existing_entities or {}
            )
        
        existing_person_context: Optional[Dict[str, List[Dict[str, Any]]]] = None
        person_id = resolved.get("person", {}).get("id") if resolved.get("person") else None
        if person_id and self.neo4j_service:
            existing_person_context = self._fetch_person_related_entities(person_id)

        # 处理技能实体（需要消歧）
        if "skills" in entities:
            resolved["skills"] = await self._resolve_skills(
                entities["skills"],
                existing_entities.get("skills", []) if existing_entities else []
            )
        
        # 处理公司实体（需要消歧）
        if "work_experience" in entities:
            resolved["work_experience"] = await self._resolve_companies(
                entities["work_experience"],
                existing_entities.get("companies", []) if existing_entities else []
            )
            if existing_person_context:
                resolved["work_experience"] = self._filter_existing_entities(
                    resolved["work_experience"],
                    existing_person_context.get("work_experience", []),
                    ["company", "position", "start_date", "end_date", "description"],
                    entity_type="work_experience",
                )
        
        # 处理学校实体（需要消歧）
        if "education" in entities:
            resolved["education"] = await self._resolve_universities(
                entities["education"],
                existing_entities.get("universities", []) if existing_entities else []
            )
            if existing_person_context:
                resolved["education"] = self._filter_existing_entities(
                    resolved["education"],
                    existing_person_context.get("education", []),
                    ["university", "degree", "major", "start_date", "end_date"],
                    entity_type="education",
                )
        
        # 处理项目实体
        if "projects" in entities:
            resolved["projects"] = entities["projects"]
            if existing_person_context:
                resolved["projects"] = self._filter_existing_entities(
                    resolved["projects"],
                    existing_person_context.get("projects", []),
                    ["name", "description", "role"],
                    entity_type="projects",
                )
        
        return resolved
    
    async def _resolve_skills(
        self, 
        skills: List[Dict[str, Any]], 
        existing_skills: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        技能实体消歧
        
        技能容易出现多种表述方式，如：
        - Python, python, Python3 → Python
        - JavaScript, JS, js → JavaScript
        - 机器学习, ML, Machine Learning → 机器学习
        """
        resolved_skills = []
        skill_name_map = {}  # 原始名称 -> 标准名称的映射
        
        # 构建已存在技能的标准化映射
        existing_skill_names = [self._clean_text(s.get("name")) for s in existing_skills]
        skill_aliases: Dict[str, Set[str]] = {}
        
        for skill in skills:
            skill_name = self._clean_text(skill.get("name"))
            if not skill_name:
                continue
            
            # 查找最相似的已存在技能
            best_match = self._find_best_match(skill_name, existing_skill_names)
            
            if best_match:
                # 使用已存在的标准名称
                standard_name = best_match
                skill_name_map[skill_name] = standard_name
            else:
                # 标准化新技能名称
                standard_name = self._standardize_skill_name(skill_name)
                skill_name_map[skill_name] = standard_name
                existing_skill_names.append(standard_name)

            if standard_name not in skill_aliases:
                skill_aliases[standard_name] = set()
            skill_aliases[standard_name].add(skill_name)
            
            # 检查是否已添加此标准名称
            if not any(s.get("name") == standard_name for s in resolved_skills):
                resolved_skills.append({
                    **skill,
                    "name": standard_name,
                    "original_names": [skill_name]  # 记录原始名称
                })
            else:
                # 将原始名称添加到已存在的技能
                for s in resolved_skills:
                    if s.get("name") == standard_name:
                        if "original_names" not in s:
                            s["original_names"] = []
                        if skill_name not in s["original_names"]:
                            s["original_names"].append(skill_name)
        
        removed_count = max(0, len(skills) - len(resolved_skills))
        if removed_count:
            self.metrics.increment("skills_deduped", removed_count)
        for standard_name, aliases in skill_aliases.items():
            if len(aliases) <= 1:
                continue
            for alias in aliases:
                self._record_disambiguation_detail("Skill", standard_name, alias)

        return resolved_skills
    
    async def _resolve_companies(
        self,
        work_experiences: List[Dict[str, Any]],
        existing_companies: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        公司名称消歧
        
        公司名称可能有多种表述：
        - 字节跳动, ByteDance, Bytedance → 字节跳动
        - 阿里巴巴, 阿里, Alibaba → 阿里巴巴
        """
        resolved_experiences = []
        existing_company_names = [self._clean_text(c.get("name")) for c in existing_companies]
        
        for exp in work_experiences:
            company_name = self._clean_text(exp.get("company"))
            if not company_name:
                resolved_experiences.append(exp)
                continue
            
            # 查找最相似的公司名
            best_match = self._find_best_match(company_name, existing_company_names)
            
            if best_match:
                standard_name = best_match
            else:
                standard_name = self._standardize_company_name(company_name)
                existing_company_names.append(standard_name)
            
            resolved_experiences.append({
                **exp,
                "company": standard_name,
                "original_company_name": company_name
            })
        
        return resolved_experiences
    
    async def _resolve_universities(
        self,
        educations: List[Dict[str, Any]],
        existing_universities: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        学校名称消歧
        
        学校名称可能的变体：
        - 清华大学, 清华, Tsinghua University → 清华大学
        - 北京大学, 北大, Peking University → 北京大学
        """
        resolved_educations = []
        existing_uni_names = [self._clean_text(u.get("name")) for u in existing_universities]
        
        for edu in educations:
            uni_name = self._clean_text(edu.get("university"))
            if not uni_name:
                resolved_educations.append(edu)
                continue
            
            # 查找最相似的学校名
            best_match = self._find_best_match(uni_name, existing_uni_names)
            
            if best_match:
                standard_name = best_match
            else:
                standard_name = self._standardize_university_name(uni_name)
                existing_uni_names.append(standard_name)
            
            resolved_educations.append({
                **edu,
                "university": standard_name,
                "original_university_name": uni_name
            })
        
        return resolved_educations

    async def _resolve_person(
        self,
        person: Dict[str, Any],
        current_entities: Dict[str, Any],
        existing_entities: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    ) -> Dict[str, Any]:
        """对 Person 实体做消歧，顺便清理重复节点"""

        if not person:
            return person

        name = self._clean_text(person.get("name"))
        if not name:
            return person

        candidates = []
        if existing_entities and "persons" in existing_entities:
            candidates = [
                p for p in existing_entities["persons"]
                if self._clean_text(p.get("name")).lower() == name.lower()
            ]

        if not candidates:
            candidates = self._fetch_persons_by_name(name)

        duplicates = self._find_duplicate_person_records(person, candidates)
        if not duplicates:
            if (
                self._is_placeholder(person.get("email"))
                and self._is_placeholder(person.get("phone"))
            ):
                duplicates = self._find_duplicates_by_experience(
                    person,
                    candidates,
                    current_entities,
                )

            if not duplicates:
                return person

        canonical = self._choose_canonical_person(duplicates)
        duplicates_to_remove = [dup for dup in duplicates if dup.get("id") != canonical.get("id")]
        removed_persons = len(duplicates_to_remove)
        if removed_persons:
            self.metrics.increment("persons_removed", removed_persons)
            standard_name = canonical.get("name") or name
            for dup in duplicates_to_remove:
                alias = self._format_person_alias(dup)
                self._record_disambiguation_detail("Person", standard_name, alias)
        for dup in duplicates_to_remove:
            self._delete_person_branch(dup.get("id"))

        if canonical.get("id"):
            person["id"] = canonical["id"]

        if self._is_placeholder(person.get("email")) and canonical.get("email"):
            person["email"] = canonical["email"]
        if self._is_placeholder(person.get("phone")) and canonical.get("phone"):
            person["phone"] = canonical["phone"]

        person["name"] = person.get("name") or canonical.get("name")
        return person
    
    def _find_best_match(
        self, 
        name: str, 
        existing_names: List[str]
    ) -> Optional[str]:
        """
        查找最相似的已存在名称
        
        Args:
            name: 待匹配的名称
            existing_names: 已存在的名称列表
            
        Returns:
            最相似的名称，如果没有超过阈值的则返回None
        """
        name = self._clean_text(name)
        if not name or not existing_names:
            return None
        
        best_match = None
        best_similarity = 0
        
        for existing in existing_names:
            cleaned_existing = self._clean_text(existing)
            if not cleaned_existing:
                continue
            similarity = self._calculate_similarity(name, cleaned_existing)
            if similarity > best_similarity:
                best_similarity = similarity
                best_match = existing
        
        # 只有超过阈值才认为是同一实体
        if best_similarity >= self.similarity_threshold:
            return best_match
        
        return None
    
    def _calculate_similarity(self, name1: str, name2: str) -> float:
        """
        多层次相似度计算
        
        综合考虑：
        1. 字符串完全匹配
        2. 忽略大小写匹配
        3. 编辑距离（Levenshtein距离）
        4. 包含关系
        5. 首字母缩写
        """
        name1_lower = self._clean_text(name1).lower()
        name2_lower = self._clean_text(name2).lower()
        
        # 1. 完全匹配
        if name1_lower == name2_lower:
            return 1.0
        
        # 2. 一个是另一个的子串
        if name1_lower in name2_lower or name2_lower in name1_lower:
            shorter = min(len(name1_lower), len(name2_lower))
            longer = max(len(name1_lower), len(name2_lower))
            return shorter / longer * 0.95  # 包含关系给予较高分数
        
        # 3. 编辑距离相似度
        max_len = max(len(name1_lower), len(name2_lower))
        if max_len == 0:
            return 0.0
        
        edit_dist = levenshtein_distance(name1_lower, name2_lower)
        edit_similarity = 1 - (edit_dist / max_len)
        
        # 4. 首字母缩写匹配（针对技能名称）
        if self._is_abbreviation_match(name1_lower, name2_lower):
            return max(edit_similarity, 0.9)
        
        return edit_similarity
    
    def _is_abbreviation_match(self, name1: str, name2: str) -> bool:
        """
        检查是否是首字母缩写匹配
        
        例如：
        - ML 和 Machine Learning
        - NLP 和 Natural Language Processing
        - JS 和 JavaScript
        """
        # 移除空格和特殊字符
        clean1 = re.sub(r'[^a-zA-Z]', '', name1)
        clean2 = re.sub(r'[^a-zA-Z]', '', name2)
        
        if len(clean1) < 2 or len(clean2) < 2:
            return False
        
        # 检查短的是否是长的首字母缩写
        short, long = (clean1, clean2) if len(clean1) < len(clean2) else (clean2, clean1)
        
        if len(short) > 5:  # 缩写通常不超过5个字母
            return False
        
        # 简单检查：短的每个字母是否是长的单词首字母
        words = re.findall(r'[A-Z][a-z]*', long)
        if words:
            acronym = ''.join([w[0] for w in words]).lower()
            if short.lower() == acronym:
                return True
        
        return False
    
    def _standardize_skill_name(self, name: str) -> str:
        """
        标准化技能名称
        
        规则：
        1. 首字母大写（对于英文）
        2. 移除多余空格
        3. 统一常见变体
        """
        name = self._clean_text(name)
        
        # 常见技能名称标准化映射
        standard_mapping = {
            "python": "Python",
            "python3": "Python",
            "java": "Java",
            "c": "C",
            "javascript": "JavaScript",
            "js": "JavaScript",
            "c++": "C++",
            "cpp": "C++",
            "html": "HTML",
            "css": "CSS",
            "golang": "Go",
            "mysql": "MySQL",
            "mongodb": "MongoDB",
            "postgresql": "PostgreSQL",
            "redis": "Redis",
            "docker": "Docker",
            "kubernetes": "Kubernetes",
            "k8s": "Kubernetes",
            "react": "React",
            "reactjs": "React",
            "vue": "Vue",
            "vuejs": "Vue",
            "angular": "Angular",
            "django": "Django",
            "flask": "Flask",
            "spring": "Spring",
            "spring boot": "Spring Boot",
            "springboot": "Spring Boot",
            "laravel": "Laravel",
            "sql": "SQL",
            "pandas": "Pandas",
            "numpy": "NumPy",
            "matplotlib": "Matplotlib",
            "pytorch": "PyTorch",
            "tensorflow": "TensorFlow",
            "opencv": "OpenCV",
            "pyspark": "PySpark",
            "kubeflow": "Kubeflow",
            "beautifulsoup": "BeautifulSoup",
            "beautiful soup": "BeautifulSoup",
            "bs4": "BeautifulSoup",
            "nltk": "NLTK",
            "spacy": "SpaCy",
            "fasttext": "FastText",
            "aws": "AWS",
            "azure": "Azure",
            "azure databricks": "Azure Databricks",
            "powerbi": "PowerBI",
            "power bi": "PowerBI",
            "tableau": "Tableau",
            "ml": "Machine Learning",
            "machine learning": "Machine Learning",
            "nlp": "Natural Language Processing",
            "natural language processing": "Natural Language Processing",
            "cv": "Computer Vision",
        }
        
        name_lower = name.lower()
        if name_lower in standard_mapping:
            return standard_mapping[name_lower]
        
        # 如果是英文，首字母大写
        if re.match(r'^[a-zA-Z]', name):
            return name.capitalize()
        
        return name
    
    def _standardize_company_name(self, name: str) -> str:
        """
        标准化公司名称
        
        规则：
        1. 移除"有限公司"、"股份有限公司"等后缀
        2. 统一常见公司名称
        """
        name = self._clean_text(name)
        if not name:
            return name

        # 合并多余空格并保留大小写
        name = re.sub(r"\s+", " ", name)
        lower_name = name.lower()
        
        # 常见公司名称映射
        company_mapping = {
            "bytedance": "字节跳动",
            "alibaba": "阿里巴巴",
            "阿里": "阿里巴巴",
            "tencent": "腾讯",
            "baidu": "百度",
            "huawei": "华为",
            "xiaomi": "小米",
            "one97 communications limited": "One97 Communications",
            "one97 communications": "One97 Communications",
            "klp technology solutions": "KLP Technology Solutions",
            "kripa infotech": "Kripa Infotech",
            "gruvil technologies": "Gruvil Technologies",
            "sai technologies": "SAI Technologies",
            "drdo": "DRDO",
            "jb management": "JB Management",
            "kln solutions": "KLN Solutions",
        }
        
        if lower_name in company_mapping:
            return company_mapping[lower_name]
        
        # 移除公司后缀
        suffixes = [
            "有限公司", "股份有限公司", "集团", "科技", "有限责任公司",
            "Co., Ltd.", "Inc.", "Corp.", "Company", "Limited"
        ]
        for suffix in suffixes:
            if name.endswith(suffix):
                name = name[:-len(suffix)].strip()
                lower_name = name.lower()
                if lower_name in company_mapping:
                    return company_mapping[lower_name]

        # 全大写或全小写时转换为标题格式
        if name.isupper() or name.islower():
            title = name.title()
            if title.lower() in company_mapping:
                return company_mapping[title.lower()]
            return title

        return name
    
    def _standardize_university_name(self, name: str) -> str:
        """
        标准化大学名称
        
        规则：
        1. 统一常见学校名称
        2. 移除"University"等后缀（如果有中文名）
        """
        name = self._clean_text(name)

        university_mapping = {
            "清华": "清华大学",
            "tsinghua": "清华大学",
            "tsinghua university": "清华大学",
            "北大": "北京大学",
            "peking university": "北京大学",
            "pku": "北京大学",
            "复旦": "复旦大学",
            "fudan": "复旦大学",
            "上交": "上海交通大学",
            "sjtu": "上海交通大学",
            "浙大": "浙江大学",
            "zju": "浙江大学",
            "dr. jagjiban rao engineering college": "Dr. Jagjiban Rao Engineering College",
            "bhavleesh duggar college": "Bhavleesh Duggar College",
            "bhavleesh duggar college, nasik": "Bhavleesh Duggar College",
            "sgbau university": "SGBAU University",
            "sant gadge baba amravati university": "SGBAU University",
            "indian institute of technology (iit), kanpur": "IIT Kanpur",
            "indian institute of technology kanpur": "IIT Kanpur",
            "iit kanpur": "IIT Kanpur",
            "shri guru gobind singhji college of engineering and technology": "Shri Guru Gobind Singhji College of Engineering and Technology",
            "shri guru gobind singhji college of engineering": "Shri Guru Gobind Singhji College of Engineering and Technology",
        }

        name_lower = name.lower()
        if name_lower in university_mapping:
            return university_mapping[name_lower]

        if re.search(r'[\u4e00-\u9fff]', name):
            chinese_part = re.findall(r'[\u4e00-\u9fff]+', name)
            if chinese_part:
                return chinese_part[0]

        return name

    @staticmethod
    def _clean_text(value: Any) -> str:
        """将各种输入统一为去除首尾空格的字符串，None 返回空串"""

        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        return str(value).strip()

    def _fetch_persons_by_name(self, name: str) -> List[Dict[str, Any]]:
        if not self.neo4j_service:
            return []

        try:
            with self.neo4j_service.driver.session(database=self.neo4j_service.database) as session:
                query = (
                    "MATCH (p:Person) "
                    "WHERE toLower(coalesce(p.name, '')) = $name "
                    "OPTIONAL MATCH (p)-[:HAS_EXPERIENCE]->(w:WorkExperience) "
                    "OPTIONAL MATCH (p)-[:HAS_EDUCATION]->(e:Education) "
                    "OPTIONAL MATCH (p)-[:HAS_PROJECT]->(pr:Project) "
                    "RETURN p.id as id, p.name as name, p.email as email, p.phone as phone, "
                    "       collect(DISTINCT coalesce(w.company, '')) as companies, "
                    "       collect(DISTINCT coalesce(e.university, '')) as universities, "
                    "       collect(DISTINCT coalesce(pr.name, '')) as projects"
                )
                result = session.run(query, name=name.lower())
                persons = []
                for record in result:
                    persons.append(
                        {
                            "id": record["id"],
                            "name": record["name"],
                            "email": record["email"],
                            "phone": record["phone"],
                            "companies": [value for value in record["companies"] if value],
                            "universities": [value for value in record["universities"] if value],
                            "projects": [value for value in record["projects"] if value],
                        }
                    )
                return persons
        except Exception as exc:  # pragma: no cover - 数据库异常兜底
            self.logger.warning("查询Person节点失败: %s", exc)
        return []

    def _fetch_person_related_entities(self, person_id: str) -> Dict[str, List[Dict[str, Any]]]:
        if not self.neo4j_service:
            return {}

        query = (
            "MATCH (p:Person {id: $id}) "
            "OPTIONAL MATCH (p)-[:HAS_EXPERIENCE]->(w:WorkExperience) "
            "OPTIONAL MATCH (p)-[:HAS_EDUCATION]->(e:Education) "
            "OPTIONAL MATCH (p)-[:HAS_PROJECT]->(pr:Project) "
            "RETURN collect(DISTINCT w) as works, "
            "       collect(DISTINCT e) as educations, "
            "       collect(DISTINCT pr) as projects"
        )

        try:
            with self.neo4j_service.driver.session(database=self.neo4j_service.database) as session:
                record = session.run(query, id=person_id).single()
                if not record:
                    return {}

                works = [dict(node) for node in record["works"] if node]
                educations = [dict(node) for node in record["educations"] if node]
                projects = [dict(node) for node in record["projects"] if node]
                return {
                    "work_experience": works,
                    "education": educations,
                    "projects": projects,
                }
        except Exception as exc:  # pragma: no cover - 数据库异常兜底
            self.logger.warning("查询Person关联节点失败: %s", exc)
        return {}

    def _filter_existing_entities(
        self,
        new_items: List[Dict[str, Any]],
        existing_items: List[Dict[str, Any]],
        signature_fields: List[str],
        entity_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if not new_items:
            return []

        existing_signatures = {
            self._build_item_signature(item, signature_fields)
            for item in existing_items or []
        }

        filtered: List[Dict[str, Any]] = []
        for item in new_items:
            signature = self._build_item_signature(item, signature_fields)
            if signature in existing_signatures:
                if entity_type:
                    standard_label = self._build_signature_label(item, signature_fields)
                    alias_repr = self._summarize_item(item)
                    self._record_disambiguation_detail(entity_type, standard_label, alias_repr)
                continue
            filtered.append(item)
        removed_count = len(new_items) - len(filtered)
        if entity_type and removed_count > 0:
            self.metrics.increment(f"{entity_type}_filtered", removed_count)
        return filtered

    def _build_item_signature(
        self,
        item: Dict[str, Any],
        fields: List[str],
    ) -> tuple:
        values: List[str] = []
        for field in fields:
            values.append(self._clean_text(item.get(field)).lower())
        return tuple(values)

    def _find_duplicate_person_records(
        self,
        person: Dict[str, Any],
        candidates: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        normalized_name = self._clean_text(person.get("name")).lower()
        email = self._normalize_email(person.get("email"))
        phone = self._normalize_phone(person.get("phone"))

        duplicates: List[Dict[str, Any]] = []
        for candidate in candidates:
            candidate_name = self._clean_text(candidate.get("name")).lower()
            if candidate_name != normalized_name:
                continue

            email_match = self._contact_match(email, self._normalize_email(candidate.get("email")))
            phone_match = self._contact_match(phone, self._normalize_phone(candidate.get("phone")))

            if email_match or phone_match:
                duplicates.append(candidate)

        return duplicates

    def _find_duplicates_by_experience(
        self,
        person: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        current_entities: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """通过项目/教育/工作经历比对识别同名的重复人员"""

        if not current_entities:
            return []

        target_signature = self._build_experience_signature_from_entities(current_entities)
        if not self._has_experience_signature(target_signature):
            return []

        duplicates: List[Dict[str, Any]] = []
        for candidate in candidates:
            candidate_signature = self._build_experience_signature_from_candidate(candidate)
            if not self._has_experience_signature(candidate_signature):
                continue

            similarity = self._calculate_experience_signature_similarity(
                target_signature,
                candidate_signature,
            )
            if similarity >= self.experience_similarity_threshold:
                duplicates.append(candidate)

        return duplicates

    def _build_experience_signature_from_entities(
        self,
        entities: Dict[str, Any],
    ) -> Dict[str, Set[str]]:
        signature: Dict[str, Set[str]] = {
            "companies": set(),
            "universities": set(),
            "projects": set(),
        }

        work_items = entities.get("work_experience", []) if isinstance(entities, dict) else []
        for experience in work_items:
            company = self._clean_text(experience.get("company")).lower()
            if company:
                signature["companies"].add(company)

        education_items = entities.get("education", []) if isinstance(entities, dict) else []
        for education in education_items:
            university = self._clean_text(education.get("university")).lower()
            if university:
                signature["universities"].add(university)

        project_items = entities.get("projects", []) if isinstance(entities, dict) else []
        for project in project_items:
            name = self._clean_text(project.get("name")).lower()
            if name:
                signature["projects"].add(name)

        return signature

    def _build_experience_signature_from_candidate(
        self,
        candidate: Dict[str, Any],
    ) -> Dict[str, Set[str]]:
        signature: Dict[str, Set[str]] = {
            "companies": set(),
            "universities": set(),
            "projects": set(),
        }

        for company in candidate.get("companies", []) or []:
            cleaned = self._clean_text(company).lower()
            if cleaned:
                signature["companies"].add(cleaned)

        for university in candidate.get("universities", []) or []:
            cleaned = self._clean_text(university).lower()
            if cleaned:
                signature["universities"].add(cleaned)

        for project in candidate.get("projects", []) or []:
            cleaned = self._clean_text(project).lower()
            if cleaned:
                signature["projects"].add(cleaned)

        return signature

    @staticmethod
    def _has_experience_signature(signature: Dict[str, Set[str]]) -> bool:
        return any(signature.get(key) for key in ("companies", "universities", "projects"))

    def _calculate_experience_signature_similarity(
        self,
        left: Dict[str, Set[str]],
        right: Dict[str, Set[str]],
    ) -> float:
        weights = {
            "companies": 0.4,
            "universities": 0.3,
            "projects": 0.3,
        }

        total_weight = 0.0
        score = 0.0

        for key, weight in weights.items():
            left_set = left.get(key, set())
            right_set = right.get(key, set())
            if not left_set or not right_set:
                continue

            union_size = len(left_set | right_set)
            if union_size == 0:
                continue

            overlap = len(left_set & right_set) / union_size
            score += overlap * weight
            total_weight += weight

        if total_weight == 0.0:
            return 0.0

        return score / total_weight

    @staticmethod
    def _choose_canonical_person(persons: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not persons:
            return {}

        def score(item: Dict[str, Any]) -> int:
            email = item.get("email")
            phone = item.get("phone")
            s = 0
            if email and email != PLACEHOLDER_VALUE:
                s += 1
            if phone and phone != PLACEHOLDER_VALUE:
                s += 1
            return s

        return sorted(persons, key=score, reverse=True)[0]

    def _delete_person_branch(self, person_id: Optional[str]) -> None:
        if not self.neo4j_service or not person_id:
            return

        query = """
        MATCH (p:Person {id: $id})
        OPTIONAL MATCH (p)-[:HAS_EXPERIENCE]->(w:WorkExperience)
        OPTIONAL MATCH (p)-[:HAS_EDUCATION]->(e:Education)
        OPTIONAL MATCH (p)-[:HAS_PROJECT]->(pr:Project)
           WITH p,
               [node IN collect(DISTINCT w) WHERE node IS NOT NULL] as works,
               [node IN collect(DISTINCT e) WHERE node IS NOT NULL] as edus,
               [node IN collect(DISTINCT pr) WHERE node IS NOT NULL] as projects
           FOREACH (node IN works | DETACH DELETE node)
           FOREACH (node IN edus | DETACH DELETE node)
           FOREACH (node IN projects | DETACH DELETE node)
        DETACH DELETE p
        """

        try:
            with self.neo4j_service.driver.session(database=self.neo4j_service.database) as session:
                session.run(query, id=person_id)
        except Exception as exc:  # pragma: no cover - 防御性兜底
            self.logger.warning("删除重复Person节点失败: %s", exc)

    @staticmethod
    def _normalize_email(value: Any) -> str:
        if not value or value == PLACEHOLDER_VALUE:
            return ""
        return value.strip().lower()

    @staticmethod
    def _normalize_phone(value: Any) -> str:
        if not value or value == PLACEHOLDER_VALUE:
            return ""
        digits = re.sub(r"\D", "", str(value))
        return digits

    @staticmethod
    def _contact_match(left: str, right: str) -> bool:
        if not left or not right:
            return False
        return left == right

    @staticmethod
    def _is_placeholder(value: Any) -> bool:
        if value is None:
            return True
        return str(value).strip() in ("", PLACEHOLDER_VALUE)
    
    async def get_disambiguation_report(self) -> Dict[str, Any]:
        """
        生成消歧报告
        
        Returns:
            消歧统计信息
        """
        metrics_snapshot = self.metrics.snapshot()
        runtime_details = self.store.snapshot()
        runtime_total = sum(detail.get("merged_count", 0) for detail in runtime_details)

        report = {
            "total_disambiguated": runtime_total,
            "runtime_total_disambiguated": runtime_total,
            "by_type": {
                "persons": metrics_snapshot.get("persons_removed", 0),
                "skills": metrics_snapshot.get("skills_deduped", 0),
                "work_experience": metrics_snapshot.get("work_experience_filtered", 0),
                "education": metrics_snapshot.get("education_filtered", 0),
                "projects": metrics_snapshot.get("projects_filtered", 0),
                "companies": metrics_snapshot.get("work_experience_filtered", 0),
                "universities": metrics_snapshot.get("education_filtered", 0),
            },
            "runtime_metrics": metrics_snapshot,
            "runtime_details": runtime_details,
            "details": list(runtime_details),
        }

        return report

    def _record_disambiguation_detail(
        self,
        entity_type: Optional[str],
        standard_name: Optional[str],
        original_name: Optional[str],
    ) -> None:
        if not self.store:
            return
        normalized_type = self._normalize_entity_type(entity_type)
        self.store.record(normalized_type, standard_name or "Unknown", original_name or "")

    @staticmethod
    def _normalize_entity_type(entity_type: Optional[str]) -> str:
        if not entity_type:
            return "Unknown"
        mapping = {
            "work_experience": "WorkExperience",
            "education": "Education",
            "projects": "Project",
            "person": "Person",
            "skills": "Skill",
        }
        if entity_type in mapping:
            return mapping[entity_type]
        return entity_type.replace("_", " ").title()

    def _build_signature_label(self, item: Dict[str, Any], fields: List[str]) -> str:
        parts: List[str] = []
        for field in fields:
            value = self._clean_text(item.get(field))
            if value:
                parts.append(f"{field}={value}")
        return " | ".join(parts) if parts else "N/A"

    def _summarize_item(self, item: Dict[str, Any]) -> str:
        keys = ["company", "position", "description", "university", "degree", "major", "name"]
        parts: List[str] = []
        for key in keys:
            value = self._clean_text(item.get(key))
            if value:
                parts.append(f"{key}:{value}")
        return " | ".join(parts) if parts else str(item)

    def _format_person_alias(self, person: Dict[str, Any]) -> str:
        name = self._clean_text(person.get("name"))
        email = self._normalize_email(person.get("email"))
        phone = self._normalize_phone(person.get("phone"))
        parts = [p for p in [name, email, phone] if p]
        return " | ".join(parts) if parts else person.get("id", "unknown")
