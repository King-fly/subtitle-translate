from typing import Optional, Dict, Any
from src.domain.ports import TaskManagerPort


class ManageTranslationTaskUseCase:
    """管理翻译任务用例"""
    
    def __init__(self, task_manager: TaskManagerPort):
        """
        初始化任务管理用例
        
        Args:
            task_manager: 任务管理器接口实现
        """
        self.task_manager = task_manager
    
    async def create_task(self, original_filename: str, task_func, *args, **kwargs) -> str:
        """
        创建翻译任务
        
        Args:
            original_filename: 原始文件名
            task_func: 任务执行函数
            *args: 任务函数参数
            **kwargs: 任务函数关键字参数
        
        Returns:
            任务ID
        """
        return await self.task_manager.create_task(original_filename, task_func, *args, **kwargs)
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        获取任务状态
        
        Args:
            task_id: 任务ID
        
        Returns:
            任务状态字典，如果任务不存在则返回None
        """
        return self.task_manager.get_task_status(task_id)
    
    def cleanup_completed_tasks(self, max_age: int = 3600) -> int:
        """
        清理已完成任务
        
        Args:
            max_age: 最大保留时间（秒）
        
        Returns:
            清理的任务数量
        """
        return self.task_manager.cleanup_completed_tasks(max_age)