import asyncio
import logging
import re
from typing import List
from src.domain.ports import TranslationServicePort

import ollama

logger = logging.getLogger(__name__)


class TranslationServiceImpl(TranslationServicePort):
    """基于Ollama的翻译服务实现"""
    
    def __init__(self, model: str = "deepseek-r1:8b", batch_size: int = 10, max_retries: int = 3):
        """
        初始化翻译服务
        
        Args:
            model: 使用的Ollama模型名称
            batch_size: 批处理大小
            max_retries: 最大重试次数
        """
        self.model = model
        self.batch_size = batch_size
        self.max_retries = max_retries
        self.client = ollama.AsyncClient()
        
    async def translate_text(self, text: str, source_lang: str = "en", target_lang: str = "zh") -> str:
        """
        翻译单个文本
        
        Args:
            text: 待翻译的文本
            source_lang: 源语言
            target_lang: 目标语言
            
        Returns:
            翻译后的文本
        """
        prompt = f"""
        请将以下{source_lang}文本翻译成{target_lang}，保持原意准确，语言自然流畅：
        
        {text}
        
        翻译结果：
        """
        
        for attempt in range(self.max_retries):
            try:
                logger.info(f"使用模型 {self.model} 进行翻译")
                response = await self.client.generate(
                    model=self.model,
                    prompt=prompt,
                    stream=False,
                    options={
                        "temperature": 0.7,
                        "max_tokens": 1024
                    }
                )
                
                translated_text = response.get("response", "").strip()
                
                # 移除可能的前缀或后缀标记
                if translated_text.startswith("翻译结果："):
                    translated_text = translated_text[5:].strip()
                
                return translated_text
                
            except Exception as e:
                logger.error(f"翻译失败 (尝试 {attempt + 1}/{self.max_retries}): {str(e)}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(1)  # 等待后重试
                else:
                    raise Exception(f"翻译失败，已重试{self.max_retries}次: {str(e)}")
    
    async def translate_batch(self, texts: List[str], source_lang: str = "en", target_lang: str = "zh") -> List[str]:
        """
        批量翻译文本
        
        Args:
            texts: 待翻译的文本列表
            source_lang: 源语言
            target_lang: 目标语言
            
        Returns:
            翻译后的文本列表
        """
        translated_texts = []
        
        # 分批处理文本
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            
            # 构建上下文连贯的批处理提示
            context_prompt = f"""
            请将以下{source_lang}文本段落翻译成{target_lang}。这些段落来自同一个视频的字幕，请注意保持上下文的连贯性和一致性。
            
            原文段落：
            """
            
            for j, text in enumerate(batch):
                context_prompt += f"{j + 1}. {text}\n"
            
            context_prompt += "\n翻译结果（请保持相同的编号格式）：\n"
            
            try:
                logger.info(f"使用模型 {self.model} 进行批处理翻译")
                response = await self.client.generate(
                    model=self.model,
                    prompt=context_prompt,
                    stream=False,
                    options={
                        "temperature": 0.7,
                        "max_tokens": 2048
                    }
                )
                
                batch_result = response.get("response", "").strip()
                
                # 解析编号格式的结果
                pattern = r'(\d+)\.\s*(.+?)(?=\n\d+\.|$)'
                matches = re.findall(pattern, batch_result, re.DOTALL)
                
                if len(matches) == len(batch):
                    # 如果解析成功，按顺序添加翻译结果
                    batch_translated = [match[1].strip() for match in sorted(matches, key=lambda x: int(x[0]))]
                else:
                    # 如果解析失败，逐句翻译
                    logger.warning(f"批处理解析失败，回退到逐句翻译: {batch_result}")
                    batch_translated = []
                    for text in batch:
                        translated = await self.translate_text(text, source_lang, target_lang)
                        batch_translated.append(translated)
                
                translated_texts.extend(batch_translated)
                
            except Exception as e:
                logger.error(f"批处理翻译失败: {str(e)}")
                # 回退到逐句翻译
                for text in batch:
                    try:
                        translated = await self.translate_text(text, source_lang, target_lang)
                        translated_texts.append(translated)
                    except Exception as e:
                        logger.error(f"单句翻译失败: {str(e)}")
                        translated_texts.append(f"[翻译失败: {text}]")
        
        return translated_texts
    
    async def translate_with_context(self, texts: List[str], source_lang: str = "en", target_lang: str = "zh", 
                                   context_size: int = 3) -> List[str]:
        """
        带上下文的翻译，保持字幕的连贯性
        
        Args:
            texts: 待翻译的文本列表
            source_lang: 源语言
            target_lang: 目标语言
            context_size: 上下文窗口大小
            
        Returns:
            翻译后的文本列表
        """
        translated_texts = []
        
        for i in range(0, len(texts)):
            # 构建上下文窗口
            start_idx = max(0, i - context_size)
            end_idx = min(len(texts), i + context_size + 1)
            
            context_window = texts[start_idx:end_idx]
            
            # 标记当前要翻译的文本
            marked_window = []
            for j, text in enumerate(context_window):
                if start_idx + j == i:
                    marked_window.append(f"[需要翻译] {text}")
                else:
                    marked_window.append(f"[上下文参考] {text}")
            
            prompt = f"""
            请将以下{source_lang}文本中标记为"[需要翻译]"的内容翻译成{target_lang}。
            其他标记为"[上下文参考]"的内容是提供上下文参考，请不要翻译它们。
            请注意保持翻译与上下文的连贯性。
            
            {source_lang}原文：
            """
            
            for text in marked_window:
                prompt += f"- {text}\n"
            
            prompt += f"\n请只返回{target_lang}翻译结果，不要包含任何其他内容：\n"
            
            try:
                response = await self.client.generate(
                    model=self.model,
                    prompt=prompt,
                    stream=False,
                    options={
                        "temperature": 0.7,
                        "max_tokens": 1024
                    }
                )
                
                translated = response.get("response", "").strip()
                
                # 清理可能的前缀
                if "[需要翻译]" in translated:
                    translated = translated.split("[需要翻译]", 1)[1].strip()
                
                translated_texts.append(translated)
                
            except Exception as e:
                logger.error(f"上下文翻译失败: {str(e)}")
                # 回退到简单翻译
                try:
                    translated = await self.translate_text(texts[i], source_lang, target_lang)
                    translated_texts.append(translated)
                except Exception:
                    translated_texts.append(f"[翻译失败: {texts[i]}]")
        
        return translated_texts