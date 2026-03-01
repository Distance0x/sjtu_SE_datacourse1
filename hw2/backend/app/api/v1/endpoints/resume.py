"""简历上传、解析API"""
from fastapi import APIRouter, UploadFile, File, HTTPException
from pathlib import Path
import uuid
from datetime import datetime
import json

from app.schemas.resume import ResumeUploadResponse, ResumeDetail
from app.services.pdf_extractor import PDFExtractorService
from app.core.config import settings

router = APIRouter()


@router.post("/upload", response_model=ResumeUploadResponse)
async def upload_resume(file: UploadFile = File(...)):
    """
    上传简历文件
    
    Args:
        file: PDF文件
        
    Returns:
        上传响应信息
    """
    # 检查文件类型
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="只支持PDF格式文件")
    
    # 生成唯一ID
    resume_id = str(uuid.uuid4())
    
    # 保存文件
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(exist_ok=True)
    
    file_path = upload_dir / f"{resume_id}.pdf"
    
    try:
        content = await file.read()
        
        # 检查文件大小
        if len(content) > settings.MAX_UPLOAD_SIZE:
            raise HTTPException(status_code=400, detail="文件大小超过限制")
        
        with open(file_path, "wb") as f:
            f.write(content)
        
        # 提取文本
        pdf_service = PDFExtractorService()
        text_content = await pdf_service.extract_text_from_pdf(str(file_path))
        
        # 保存文本
        text_file = upload_dir / f"{resume_id}.txt"
        with open(text_file, "w", encoding="utf-8") as f:
            f.write(text_content)
        
        return ResumeUploadResponse(
            resume_id=resume_id,
            filename=file.filename,
            file_size=len(content),
            upload_time=datetime.now(),
            status="uploaded"
        )
    
    except Exception as e:
        # 清理文件
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=f"文件处理失败: {str(e)}")


@router.get("/list")
async def list_resumes():
    """
    列出已上传的简历（基于上传目录中的 PDF 文件）
    """
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(exist_ok=True)

    items = []
    for pdf_path in sorted(upload_dir.glob("*.pdf")):
        resume_id = pdf_path.stem
        items.append({
            "resume_id": resume_id,
            "filename": pdf_path.name,
            "file_size": pdf_path.stat().st_size,
            "created_at": datetime.fromtimestamp(pdf_path.stat().st_ctime),
            "updated_at": datetime.fromtimestamp(pdf_path.stat().st_mtime),
        })

    return {"items": items, "count": len(items)}


@router.get("/count")
async def count_resumes():
    """
    返回已上传简历数量
    """
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(exist_ok=True)
    count = len(list(upload_dir.glob("*.pdf")))
    return {"count": count}


@router.get("/{resume_id}", response_model=ResumeDetail)
async def get_resume_detail(resume_id: str):
    """
    获取简历详情
    
    Args:
        resume_id: 简历ID
        
    Returns:
        简历详情
    """
    upload_dir = Path(settings.UPLOAD_DIR)
    text_file = upload_dir / f"{resume_id}.txt"
    
    if not text_file.exists():
        raise HTTPException(status_code=404, detail="简历不存在")
    
    # 读取文本内容
    with open(text_file, "r", encoding="utf-8") as f:
        text_content = f.read()
    
    return ResumeDetail(
        resume_id=resume_id,
        filename=f"{resume_id}.pdf",
        text_content=text_content,
        extracted_entities=None,
        status="uploaded",
        created_at=datetime.fromtimestamp(text_file.stat().st_ctime),
        updated_at=datetime.fromtimestamp(text_file.stat().st_mtime)
    )
