from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
import tempfile
import shutil
import asyncio
import logging
import time

from src.application.usecases.translate_text_usecase import TranslateTextUseCase
from src.application.usecases.translate_srt_file_usecase import TranslateSRTFileUseCase
from src.application.usecases.manage_translation_task_usecase import ManageTranslationTaskUseCase
from src.infrastructure.adapters.srt_repository_impl import SRTRepositoryImpl
from src.infrastructure.adapters.translation_service_impl import TranslationServiceImpl
from src.infrastructure.adapters.task_manager_impl import TaskManagerImpl

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="SRT字幕翻译服务",
    description="基于Ollama模型的SRT字幕文件翻译API",
    version="1.0.0"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 在生产环境中应该设置具体的域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 创建服务实例
# 基础设施层
_srt_repository = SRTRepositoryImpl()
_translation_service = TranslationServiceImpl(model="deepseek-r1:8b", batch_size=10)
_task_manager = TaskManagerImpl(max_concurrent_tasks=3)

# 应用层用例
_translate_text_usecase = TranslateTextUseCase(_translation_service)
_translate_srt_file_usecase = TranslateSRTFileUseCase(
    _srt_repository, _translation_service, _task_manager
)
_manage_translation_task_usecase = ManageTranslationTaskUseCase(_task_manager)

# 创建临时目录
TEMP_DIR = tempfile.mkdtemp(prefix="srt_translator_")
os.makedirs(TEMP_DIR, exist_ok=True)

# Pydantic模型
class TranslationRequest(BaseModel):
    texts: List[str]
    source_lang: str = "en"
    target_lang: str = "zh"

class TranslationResponse(BaseModel):
    translated_texts: List[str]
    status: str

class TaskStatusResponse(BaseModel):
    task_id: str
    original_filename: str
    status: str
    progress: float
    total_items: int
    completed_items: int
    start_time: float
    end_time: Optional[float] = None
    error_message: Optional[str] = None
    elapsed_time: float
    estimated_time_remaining: Optional[float] = None

# 处理SRT文件翻译的异步函数
async def _process_srt_translation(task_id: str, input_file_path: str, output_file_path: str):
    """处理SRT文件翻译的内部函数"""
    try:
        await _translate_srt_file_usecase.execute(
            task_id, input_file_path, output_file_path
        )
    except Exception as e:
        logger.error(f"SRT文件翻译失败: {task_id}, 错误: {str(e)}")
        _task_manager.set_task_error(task_id, str(e))

# 启动任务管理器
@app.on_event("startup")
async def startup_event():
    await _task_manager.start()
    logger.info("应用启动完成")

# 关闭任务管理器
@app.on_event("shutdown")
async def shutdown_event():
    await _task_manager.stop()
    # 清理临时目录
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR)
    logger.info("应用关闭完成")

# 健康检查端点
@app.get("/health")
async def health_check():
    return {"status": "healthy", "active_tasks": _task_manager.get_active_tasks_count()}

# 翻译文本端点
@app.post("/api/translate/text", response_model=TranslationResponse)
async def translate_text(request: TranslationRequest):
    try:
        translated_texts = await _translate_text_usecase.execute(
            request.texts, request.source_lang, request.target_lang
        )
        
        return TranslationResponse(
            translated_texts=translated_texts,
            status="completed"
        )
    except Exception as e:
        logger.error(f"文本翻译失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"翻译失败: {str(e)}")

# 上传SRT文件端点
@app.post("/api/upload")
async def upload_srt_file(file: UploadFile = File(...)):
    if not file.filename.endswith('.srt'):
        raise HTTPException(status_code=400, detail="只支持.srt文件")
    
    try:
        # 创建临时文件路径
        temp_input_path = os.path.join(TEMP_DIR, f"{time.time()}_{file.filename}")
        temp_output_path = os.path.join(TEMP_DIR, f"{time.time()}_translated_{file.filename}")
        
        # 保存上传的文件
        with open(temp_input_path, 'wb') as f:
            content = await file.read()
            f.write(content)
        
        # 验证SRT格式
        with open(temp_input_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if not _srt_repository.validate_srt(content):
            os.remove(temp_input_path)
            raise HTTPException(status_code=400, detail="无效的SRT文件格式")
        
        # 创建翻译任务
        task_id = await _manage_translation_task_usecase.create_task(
            file.filename,
            _process_srt_translation,
            temp_input_path,
            temp_output_path
        )
        
        return {
            "task_id": task_id,
            "message": "文件上传成功，翻译任务已创建",
            "status_url": f"/api/status/{task_id}",
            "download_url": f"/api/download/{task_id}"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"文件上传失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"文件处理失败: {str(e)}")

# 获取任务状态端点
@app.get("/api/status/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str):
    status = _manage_translation_task_usecase.get_task_status(task_id)
    if not status:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return status

# 下载翻译后的SRT文件端点
@app.get("/api/download/{task_id}")
async def download_translated_file(task_id: str):
    task = _task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    if task.status != "completed":
        raise HTTPException(status_code=400, detail="翻译尚未完成")
    
    if not task.result_file_path or not os.path.exists(task.result_file_path):
        raise HTTPException(status_code=404, detail="翻译结果文件不存在")
    
    # 生成下载文件名
    original_name = task.original_filename
    download_name = f"translated_{original_name}"
    
    return FileResponse(
        path=task.result_file_path,
        filename=download_name,
        media_type='text/srt'
    )

# 清理任务端点
@app.post("/api/cleanup")
async def cleanup_tasks(max_age: int = 3600):
    cleaned_count = _manage_translation_task_usecase.cleanup_completed_tasks(max_age)
    return {
        "message": f"清理完成",
        "cleaned_count": cleaned_count
    }