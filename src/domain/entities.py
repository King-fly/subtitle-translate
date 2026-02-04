from dataclasses import dataclass
from enum import Enum
from typing import Optional


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class SubtitleItem:
    """字幕项数据类，包含序号、时间戳和文本内容"""
    index: int
    start_time: str
    end_time: str
    text: str
    
    def to_srt_format(self) -> str:
        """将字幕项转换为SRT格式字符串"""
        return f"{self.index}\n{self.start_time} --> {self.end_time}\n{self.text}\n"


@dataclass
class TranslationTask:
    """翻译任务数据类"""
    task_id: str
    original_filename: str
    start_time: float
    status: TaskStatus = TaskStatus.PENDING
    progress: float = 0.0
    total_items: int = 0
    completed_items: int = 0
    end_time: Optional[float] = None
    error_message: Optional[str] = None
    result_file_path: Optional[str] = None
    
    def update_progress(self, completed_items: int, total_items: int) -> None:
        """更新任务进度"""
        self.completed_items = completed_items
        self.total_items = total_items
        self.progress = (completed_items / total_items) * 100 if total_items > 0 else 0