from typing import List
from src.domain.ports import TranslationServicePort


class TranslateTextUseCase:
    """翻译文本用例"""
    
    def __init__(self, translation_service: TranslationServicePort):
        """
        初始化翻译文本用例
        
        Args:
            translation_service: 翻译服务接口实现
        """
        self.translation_service = translation_service
    
    async def execute(self, texts: List[str], source_lang: str = "en", target_lang: str = "zh") -> List[str]:
        """
        执行文本翻译
        
        Args:
            texts: 待翻译的文本列表
            source_lang: 源语言
            target_lang: 目标语言
        
        Returns:
            翻译后的文本列表
        """
        return await self.translation_service.translate_batch(texts, source_lang, target_lang)