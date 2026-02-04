from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from .entities import SubtitleItem, TranslationTask, TaskStatus


class SRTRepositoryPort(ABC):
    """SRT文件解析与生成接口"""
    
    @abstractmethod
    def parse(self, content: str) -> List[SubtitleItem]:
        """解析SRT格式内容"""
        pass
    
    @abstractmethod
    def generate(self, subtitles: List[SubtitleItem]) -> str:
        """生成SRT格式内容"""
        pass
    
    @abstractmethod
    def get_texts(self, subtitles: List[SubtitleItem]) -> List[str]:
        """提取字幕文本"""
        pass
    
    @abstractmethod
    def update_texts(self, subtitles: List[SubtitleItem], texts: List[str]) -> List[SubtitleItem]:
        """更新字幕文本"""
        pass
    
    @abstractmethod
    def validate_srt(self, content: str) -> bool:
        """验证SRT格式"""
        pass


class TranslationServicePort(ABC):
    """翻译服务接口"""
    
    @abstractmethod
    async def translate_text(self, text: str, source_lang: str = "en", target_lang: str = "zh") -> str:
        """翻译单个文本"""
        pass
    
    @abstractmethod
    async def translate_batch(self, texts: List[str], source_lang: str = "en", target_lang: str = "zh") -> List[str]:
        """批量翻译文本"""
        pass
    
    @abstractmethod
    async def translate_with_context(self, texts: List[str], source_lang: str = "en", target_lang: str = "zh", 
                                   context_size: int = 3) -> List[str]:
        """带上下文的翻译"""
        pass


class TaskManagerPort(ABC):
    """任务管理器接口"""
    
    @abstractmethod
    async def start(self) -> None:
        """启动任务管理器"""
        pass
    
    @abstractmethod
    async def stop(self) -> None:
        """停止任务管理器"""
        pass
    
    @abstractmethod
    async def create_task(self, original_filename: str, task_func, *args, **kwargs) -> str:
        """创建新任务"""
        pass
    
    @abstractmethod
    def get_task(self, task_id: str) -> Optional[TranslationTask]:
        """获取任务"""
        pass
    
    @abstractmethod
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        pass
    
    @abstractmethod
    def update_task_progress(self, task_id: str, completed_items: int, total_items: int) -> bool:
        """更新任务进度"""
        pass
    
    @abstractmethod
    def set_task_result(self, task_id: str, result_file_path: str) -> bool:
        """设置任务结果"""
        pass
    
    @abstractmethod
    def set_task_error(self, task_id: str, error_message: str) -> bool:
        """设置任务错误"""
        pass
    
    @abstractmethod
    def cleanup_completed_tasks(self, max_age: int = 3600) -> int:
        """清理已完成任务"""
        pass
    
    @abstractmethod
    def get_active_tasks_count(self) -> int:
        """获取活动任务数量"""
        pass