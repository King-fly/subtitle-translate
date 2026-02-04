import asyncio
import uuid
import time
from typing import Dict, Any, Optional, List
from src.domain.ports import TaskManagerPort
from src.domain.entities import TranslationTask, TaskStatus
import logging

logger = logging.getLogger(__name__)


class TaskManagerImpl(TaskManagerPort):
    """任务管理器的具体实现"""
    
    def __init__(self, max_concurrent_tasks: int = 5):
        """
        初始化任务管理器
        
        Args:
            max_concurrent_tasks: 最大并发任务数
        """
        self.tasks: Dict[str, TranslationTask] = {}
        self.task_queue: asyncio.Queue = asyncio.Queue()
        self.max_concurrent_tasks = max_concurrent_tasks
        self.active_tasks: int = 0
        self.worker_tasks: List[asyncio.Task] = []
        self.is_running = False
    
    async def start(self) -> None:
        """启动任务管理器"""
        if self.is_running:
            return
            
        self.is_running = True
        
        # 创建工作线程
        for i in range(self.max_concurrent_tasks):
            task = asyncio.create_task(self._worker(i))
            self.worker_tasks.append(task)
            
        logger.info(f"任务管理器已启动，最大并发任务数: {self.max_concurrent_tasks}")
    
    async def stop(self) -> None:
        """停止任务管理器"""
        if not self.is_running:
            return
            
        self.is_running = False
        
        # 取消所有工作线程
        for task in self.worker_tasks:
            task.cancel()
            
        # 等待所有工作线程完成
        await asyncio.gather(*self.worker_tasks, return_exceptions=True)
        
        self.worker_tasks.clear()
        logger.info("任务管理器已停止")
    
    async def _worker(self, worker_id: int) -> None:
        """工作线程，处理任务队列中的任务"""
        logger.info(f"工作线程 {worker_id} 已启动")
        
        try:
            while self.is_running:
                try:
                    # 从队列获取任务
                    task_data = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)
                    task_id = task_data["task_id"]
                    task_func = task_data["task_func"]
                    task_args = task_data["args"]
                    task_kwargs = task_data["kwargs"]
                    
                    logger.info(f"工作线程 {worker_id} 开始处理任务: {task_id}")
                    
                    # 更新任务状态
                    if task_id in self.tasks:
                        self.tasks[task_id].status = TaskStatus.PROCESSING
                    
                    # 执行任务
                    try:
                        await task_func(task_id, *task_args, **task_kwargs)
                        
                        # 更新任务状态为完成
                        if task_id in self.tasks:
                            self.tasks[task_id].status = TaskStatus.COMPLETED
                            self.tasks[task_id].end_time = time.time()
                            self.tasks[task_id].progress = 100.0
                            
                        logger.info(f"工作线程 {worker_id} 完成任务: {task_id}")
                        
                    except Exception as e:
                        # 更新任务状态为失败
                        if task_id in self.tasks:
                            self.tasks[task_id].status = TaskStatus.FAILED
                            self.tasks[task_id].end_time = time.time()
                            self.tasks[task_id].error_message = str(e)
                            
                        logger.error(f"工作线程 {worker_id} 任务失败: {task_id}, 错误: {str(e)}")
                        
                    finally:
                        self.active_tasks -= 1
                        self.task_queue.task_done()
                        
                except asyncio.TimeoutError:
                    # 超时，继续下一次循环
                    continue
                    
        except asyncio.CancelledError:
            logger.info(f"工作线程 {worker_id} 被取消")
            raise
            
        except Exception as e:
            logger.error(f"工作线程 {worker_id} 发生错误: {str(e)}")
    
    async def create_task(self, original_filename: str, task_func, *args, **kwargs) -> str:
        """
        创建新任务并加入队列
        
        Args:
            original_filename: 原始文件名
            task_func: 任务函数
            *args: 任务函数参数
            **kwargs: 任务函数关键字参数
            
        Returns:
            任务ID
        """
        task_id = str(uuid.uuid4())
        
        # 创建任务对象
        task = TranslationTask(
            task_id=task_id,
            original_filename=original_filename,
            start_time=time.time()
        )
        
        self.tasks[task_id] = task
        
        # 将任务加入队列
        await self.task_queue.put({
            "task_id": task_id,
            "task_func": task_func,
            "args": args,
            "kwargs": kwargs
        })
        
        self.active_tasks += 1
        
        logger.info(f"创建新任务: {task_id}, 文件名: {original_filename}")
        
        return task_id
    
    def get_task(self, task_id: str) -> Optional[TranslationTask]:
        """
        获取任务对象
        
        Args:
            task_id: 任务ID
            
        Returns:
            任务对象，如果不存在则返回None
        """
        return self.tasks.get(task_id)
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        获取任务状态
        
        Args:
            task_id: 任务ID
            
        Returns:
            任务状态字典，如果任务不存在则返回None
        """
        task = self.get_task(task_id)
        if not task:
            return None
        
        # 构建任务状态响应
        status = {
            "task_id": task.task_id,
            "original_filename": task.original_filename,
            "status": task.status.value,
            "progress": task.progress,
            "total_items": task.total_items,
            "completed_items": task.completed_items,
            "start_time": task.start_time,
            "end_time": task.end_time,
            "error_message": task.error_message,
            "elapsed_time": task.end_time - task.start_time if task.end_time else time.time() - task.start_time,
            "estimated_time_remaining": self._calculate_estimated_time_remaining(task)
        }
        
        return status
    
    def update_task_progress(self, task_id: str, completed_items: int, total_items: int) -> bool:
        """
        更新任务进度
        
        Args:
            task_id: 任务ID
            completed_items: 已完成项数
            total_items: 总项数
            
        Returns:
            是否更新成功
        """
        task = self.get_task(task_id)
        if task:
            task.update_progress(completed_items, total_items)
            return True
        return False
    
    def set_task_result(self, task_id: str, result_file_path: str) -> bool:
        """
        设置任务结果文件路径
        
        Args:
            task_id: 任务ID
            result_file_path: 结果文件路径
            
        Returns:
            是否设置成功
        """
        task = self.get_task(task_id)
        if task:
            task.result_file_path = result_file_path
            task.status = TaskStatus.COMPLETED
            task.end_time = time.time()
            task.progress = 100.0
            return True
        return False
    
    def set_task_error(self, task_id: str, error_message: str) -> bool:
        """
        设置任务错误信息
        
        Args:
            task_id: 任务ID
            error_message: 错误信息
            
        Returns:
            是否设置成功
        """
        task = self.get_task(task_id)
        if task:
            task.error_message = error_message
            task.status = TaskStatus.FAILED
            task.end_time = time.time()
            return True
        return False
    
    def cleanup_completed_tasks(self, max_age: int = 3600) -> int:
        """
        清理已完成的任务
        
        Args:
            max_age: 最大保留时间（秒）
            
        Returns:
            清理的任务数量
        """
        current_time = time.time()
        tasks_to_remove = []
        
        for task_id, task in self.tasks.items():
            if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED]:
                if task.end_time and (current_time - task.end_time) > max_age:
                    tasks_to_remove.append(task_id)
        
        for task_id in tasks_to_remove:
            del self.tasks[task_id]
            
        logger.info(f"清理了 {len(tasks_to_remove)} 个已完成任务")
        
        return len(tasks_to_remove)
    
    def get_active_tasks_count(self) -> int:
        """
        获取活动任务数量
        
        Returns:
            活动任务数量
        """
        return self.active_tasks
    
    def _calculate_estimated_time_remaining(self, task: TranslationTask) -> Optional[float]:
        """
        计算预计剩余时间
        
        Args:
            task: 任务对象
            
        Returns:
            预计剩余时间（秒）
        """
        if task.status == TaskStatus.COMPLETED or task.progress <= 0:
            return None
        
        elapsed = time.time() - task.start_time
        return (elapsed / task.progress) - elapsed