"""Neo4j数据库驱动单例模块"""
import os
from neo4j import GraphDatabase
from app.core.config import settings


class Neo4jDriver:
    """Neo4j驱动单例类"""
    
    _instance = None
    _driver = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._driver is None:
            # 兼容 NEO4J_USERNAME 键名
            username = settings.NEO4J_USER or os.environ.get("NEO4J_USERNAME", "neo4j")
            self._driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(username, settings.NEO4J_PASSWORD)
            )
    
    def get_driver(self):
        """获取驱动实例"""
        return self._driver
    
    def close(self):
        """关闭驱动连接"""
        if self._driver:
            self._driver.close()
            self._driver = None


# 全局实例
neo4j_driver = Neo4jDriver()
