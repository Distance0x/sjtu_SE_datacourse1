"""PDF文本提取服务"""
import pdfplumber
from pathlib import Path


class PDFExtractorService:
    """PDF文本提取服务类"""
    
    @staticmethod
    async def extract_text_from_pdf(file_path: str) -> str:
        """
        从PDF文件中提取文本
        
        Args:
            file_path: PDF文件路径
            
        Returns:
            提取的文本内容
        """
        text_content = []
        
        try:
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_content.append(text)
            
            return "\n".join(text_content)
        except Exception as e:
            raise Exception(f"PDF文本提取失败: {str(e)}")
