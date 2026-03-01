"""图谱节点和关系模型"""
from enum import Enum


class EntityType(str, Enum):
    """实体类型枚举"""
    PERSON = "Person"
    EDUCATION = "Education"
    WORK_EXPERIENCE = "WorkExperience"
    SKILL = "Skill"
    PROJECT = "Project"
    COMPANY = "Company"
    UNIVERSITY = "University"
    MAJOR = "Major"


class RelationType(str, Enum):
    """关系类型枚举"""
    HAS_EDUCATION = "HAS_EDUCATION"
    HAS_EXPERIENCE = "HAS_EXPERIENCE"
    HAS_SKILL = "HAS_SKILL"
    HAS_PROJECT = "HAS_PROJECT"
    WORKS_AT = "WORKS_AT"
    STUDIED_AT = "STUDIED_AT"
    MAJORED_IN = "MAJORED_IN"
    USED_SKILL = "USED_SKILL"
    REQUIRES_SKILL = "REQUIRES_SKILL"
