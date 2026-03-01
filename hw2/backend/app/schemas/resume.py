"""简历相关Schema"""
from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime


class ResumeUploadResponse(BaseModel):
    """简历上传响应"""
    resume_id: str
    filename: str
    file_size: int
    upload_time: datetime
    status: str  # "uploaded", "processing", "completed", "failed"


class ResumeDetail(BaseModel):
    """简历详情"""
    resume_id: str
    filename: str
    text_content: Optional[str] = None
    extracted_entities: Optional[dict] = None
    status: str
    created_at: datetime
    updated_at: datetime
