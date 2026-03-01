"""应用配置模块"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional, List


class Settings(BaseSettings):
    """应用配置类"""
    
    # 允许从 .env 读取，同时忽略未声明的额外变量（如 HF_ENDPOINT 等）
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

    # 基础配置
    APP_NAME: str = "Resume Knowledge Graph System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = Field(default=False, env="DEBUG")
    
    # Neo4j配置
    NEO4J_URI: str = Field(default="bolt://localhost:7687", env="NEO4J_URI")
    NEO4J_USER: str = Field(default="neo4j", env="NEO4J_USER")
    NEO4J_PASSWORD: str = Field(default="password", env="NEO4J_PASSWORD")
    NEO4J_DATABASE: str = Field(default="neo4j", env="NEO4J_DATABASE")
    
    # LTP配置
    LTP_MODEL_PATH: str = Field(default="LTP/small", env="LTP_MODEL_PATH")
    
    # 文件上传配置
    UPLOAD_DIR: str = Field(default="uploads", env="UPLOAD_DIR")
    MAX_UPLOAD_SIZE: int = Field(default=10485760, env="MAX_UPLOAD_SIZE")  # 10MB
    
    # 实体消歧配置
    SIMILARITY_THRESHOLD: float = Field(default=0.85, env="SIMILARITY_THRESHOLD")
    
    # 大模型配置（可选）
    LLM_ENABLED: bool = Field(default=True, env="LLM_ENABLED")
    LLM_API_BASE: Optional[str] = Field(default=None, env="LLM_API_BASE")
    LLM_API_KEY: Optional[str] = Field(default=None, env="LLM_API_KEY")
    LLM_API_KEYS: Optional[List[str]] = Field(default=None, env="LLM_API_KEYS")
    LLM_MODEL: str = Field(default="gpt-4.1", env="LLM_MODEL")
    LLM_TIMEOUT: int = Field(default=60, env="LLM_TIMEOUT")
    LLM_MAX_RETRIES: int = Field(default=3, env="LLM_MAX_RETRIES")
    

settings = Settings()
