"""LTP文本分析服务"""
from ltp import LTP
from typing import Dict, List, Any
from app.core.config import settings


class LTPService:
    """LTP文本分析服务类"""
    
    _instance = None
    _ltp = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._ltp is None:
            try:
                self._ltp = LTP(settings.LTP_MODEL_PATH)
            except Exception as e:
                print(f"LTP模型加载失败: {e}，使用默认路径")
                self._ltp = LTP("small")
    
    async def analyze_text(self, text: str) -> Dict[str, Any]:
        """
        使用LTP分析文本
        
        Args:
            text: 待分析文本
            
        Returns:
            分析结果，包含分词、词性、命名实体等
        """
        # 分段处理长文本
        sentences = self._split_text(text)
        
        all_results = {
            "words": [],
            "pos": [],
            "ner": [],
            "dep": []
        }
        
        for sentence in sentences:
            if not sentence.strip():
                continue
                
            try:
                # LTP分析
                result = self._ltp.pipeline([sentence], tasks=["cws", "pos", "ner", "dep"])
                
                # 合并结果
                if result.cws:
                    all_results["words"].extend(result.cws[0])
                if result.pos:
                    all_results["pos"].extend(result.pos[0])
                if result.ner:
                    all_results["ner"].extend(result.ner[0])
                if result.dep:
                    all_results["dep"].extend(result.dep[0])
                    
            except Exception as e:
                print(f"LTP分析失败: {e}")
                continue
        
        return all_results
    
    def _split_text(self, text: str, max_length: int = 500) -> List[str]:
        """
        分割长文本为句子
        
        Args:
            text: 原始文本
            max_length: 最大长度
            
        Returns:
            句子列表
        """
        # 先按行处理，更好适配英文简历结构（空行 / 标题分段）
        lines = text.split("\n")
        blocks: List[str] = []
        current_block = ""

        def is_section_title(line: str) -> bool:
            """判断一行是否为英文简历中的模块标题，如 SKILLS / WORK EXPERIENCE 等"""
            s = line.strip()
            if not s:
                return False
            # 长度做个简单限制，过滤掉太长的正文
            if len(s) < 3 or len(s) > 40:
                return False
            # 允许的字符：大写字母、空格和少量标点
            for ch in s:
                if not ("A" <= ch <= "Z" or ch in {" ", "-", "/", "&"}):
                    return False
            return True

        for raw_line in lines:
            line = raw_line.rstrip()

            # 空行：认为是一个段落的结束
            if not line.strip():
                if current_block.strip():
                    blocks.append(current_block.strip())
                    current_block = ""
                continue

            # 大写标题：也作为一个自然的切分点
            if is_section_title(line):
                if current_block.strip():
                    blocks.append(current_block.strip())
                    current_block = ""
                blocks.append(line.strip())
                continue

            if current_block:
                current_block += " " + line
            else:
                current_block = line

        if current_block.strip():
            blocks.append(current_block.strip())

        # 再在每个 block 内按中英文标点和长度切分
        separators = [';', '！', '？', ',', '.', '!', '?']
        sentences: List[str] = []

        for block in blocks:
            current = ""
            for char in block:
                current += char
                if char in separators or len(current) >= max_length:
                    if current.strip():
                        sentences.append(current.strip())
                    current = ""
            if current.strip():
                sentences.append(current.strip())

        return sentences
    
    def extract_entities_from_ner(self, ner_tags: List[tuple]) -> Dict[str, List[str]]:
        """
        从NER标注中提取实体
        
        Args:
            ner_tags: NER标注结果 [(tag, start, end), ...]
            
        Returns:
            按类型分组的实体字典
        """
        entities = {
            "PERSON": [],
            "ORGANIZATION": [],
            "LOCATION": [],
            "TIME": []
        }
        
        for tag, start, end in ner_tags:
            if tag.startswith("B-") or tag.startswith("I-"):
                entity_type = tag.split("-")[1]
                if entity_type in entities:
                    # 这里需要原始文本来提取实际内容
                    # 简化处理，实际应该保存word对应关系
                    pass
        
        return entities


# 全局实例
ltp_service = LTPService()
