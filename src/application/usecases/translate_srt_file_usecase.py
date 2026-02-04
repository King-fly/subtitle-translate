import asyncio
from typing import List
from src.domain.ports import SRTRepositoryPort, TranslationServicePort, TaskManagerPort
from src.domain.entities import SubtitleItem


class TranslateSRTFileUseCase:
    """翻译SRT文件用例"""
    
    def __init__(self, 
                 srt_repository: SRTRepositoryPort, 
                 translation_service: TranslationServicePort,
                 task_manager: TaskManagerPort):
        """
        初始化SRT文件翻译用例
        
        Args:
            srt_repository: SRT解析仓库接口实现
            translation_service: 翻译服务接口实现
            task_manager: 任务管理器接口实现
        """
        self.srt_repository = srt_repository
        self.translation_service = translation_service
        self.task_manager = task_manager
    
    async def execute(self, task_id: str, input_file_path: str, output_file_path: str, 
                     source_lang: str = "en", target_lang: str = "zh") -> None:
        """
        执行SRT文件翻译
        
        Args:
            task_id: 任务ID
            input_file_path: 输入SRT文件路径
            output_file_path: 输出SRT文件路径
            source_lang: 源语言
            target_lang: 目标语言
        """
        # 读取SRT文件
        with open(input_file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 解析SRT文件
        subtitles = self.srt_repository.parse(content)
        total_items = len(subtitles)
        
        # 更新任务进度
        self.task_manager.update_task_progress(task_id, 0, total_items)
        
        # 提取文本
        texts = self.srt_repository.get_texts(subtitles)
        
        # 翻译文本
        translated_texts = []
        batch_size = 10
        
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            
            # 翻译批次
            batch_translated = await self.translation_service.translate_batch(
                batch, source_lang, target_lang
            )
            
            translated_texts.extend(batch_translated)
            
            # 更新进度
            completed = min(i + batch_size, total_items)
            self.task_manager.update_task_progress(task_id, completed, total_items)
            
            # 短暂休息，避免系统过载
            await asyncio.sleep(0.1)
        
        # 更新字幕文本
        updated_subtitles = self.srt_repository.update_texts(subtitles, translated_texts)
        
        # 生成新的SRT内容
        srt_content = self.srt_repository.generate(updated_subtitles)
        
        # 写入输出文件
        with open(output_file_path, 'w', encoding='utf-8') as f:
            f.write(srt_content)
        
        # 设置任务结果
        self.task_manager.set_task_result(task_id, output_file_path)