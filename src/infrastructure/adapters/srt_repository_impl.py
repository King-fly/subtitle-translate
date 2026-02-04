import re
from typing import List
from src.domain.ports import SRTRepositoryPort
from src.domain.entities import SubtitleItem


class SRTRepositoryImpl(SRTRepositoryPort):
    """SRT文件解析与生成的具体实现"""
    
    def parse(self, content: str) -> List[SubtitleItem]:
        """
        解析SRT格式内容，返回字幕项列表
        
        Args:
            content: SRT格式的文本内容
            
        Returns:
            字幕项列表
        """
        # SRT格式正则表达式
        pattern = r'(\d+)\n(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})\n(.+?)(?=\n\n|\Z)'
        matches = re.findall(pattern, content, re.DOTALL)
        
        subtitles = []
        for match in matches:
            index = int(match[0])
            start_time = match[1]
            end_time = match[2]
            text = match[3].strip()
            
            # 处理多行文本
            text = text.replace('\n', ' ')
            
            subtitle = SubtitleItem(
                index=index,
                start_time=start_time,
                end_time=end_time,
                text=text
            )
            subtitles.append(subtitle)
            
        return subtitles
    
    def generate(self, subtitles: List[SubtitleItem]) -> str:
        """
        根据字幕项列表生成SRT格式内容
        
        Args:
            subtitles: 字幕项列表
            
        Returns:
            SRT格式的文本内容
        """
        srt_content = []
        for subtitle in subtitles:
            srt_content.append(subtitle.to_srt_format())
            
        return '\n'.join(srt_content)
    
    def get_texts(self, subtitles: List[SubtitleItem]) -> List[str]:
        """
        从字幕项列表中提取文本内容
        
        Args:
            subtitles: 字幕项列表
            
        Returns:
            文本内容列表
        """
        return [subtitle.text for subtitle in subtitles]
    
    def update_texts(self, subtitles: List[SubtitleItem], texts: List[str]) -> List[SubtitleItem]:
        """
        更新字幕项列表中的文本内容
        
        Args:
            subtitles: 原始字幕项列表
            texts: 新的文本内容列表
            
        Returns:
            更新后的字幕项列表
        """
        if len(subtitles) != len(texts):
            raise ValueError("字幕项数量与文本数量不匹配")
            
        updated_subtitles = []
        for i, subtitle in enumerate(subtitles):
            updated_subtitle = SubtitleItem(
                index=subtitle.index,
                start_time=subtitle.start_time,
                end_time=subtitle.end_time,
                text=texts[i]
            )
            updated_subtitles.append(updated_subtitle)
            
        return updated_subtitles
    
    def validate_srt(self, content: str) -> bool:
        """
        验证内容是否为有效的SRT格式
        
        Args:
            content: 待验证的文本内容
            
        Returns:
            是否为有效SRT格式
        """
        try:
            subtitles = self.parse(content)
            return len(subtitles) > 0
        except Exception:
            return False