import os
import json
import aiofiles
from datetime import datetime
from typing import Dict, Any, Optional
import uuid
from pathlib import Path

class FileManager:
    def __init__(self, base_path: str = "data/scraped_texts"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    async def save_scraped_text(self, 
                              url: str, 
                              clean_text: str, 
                              metadata: Dict[str, Any],
                              task_id: str,
                              format: str = "txt") -> str:
        """
        Сохраняет очищенный текст в файл
        
        Args:
            url: URL источника
            clean_text: очищенный текст
            metadata: метаданные (title, status_code и т.д.)
            task_id: ID задачи
            format: формат файла (txt, json, md)
        
        Returns:
            Путь к сохраненному файлу
        """
        # Создаем безопасное имя файла из URL
        safe_filename = self._create_safe_filename(url)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_filename}_{timestamp}.{format}"
        
        # Создаем папку для задачи
        task_folder = self.base_path / task_id
        task_folder.mkdir(exist_ok=True)
        
        file_path = task_folder / filename
        
        if format == "txt":
            await self._save_as_txt(file_path, clean_text, metadata)
        elif format == "json":
            await self._save_as_json(file_path, clean_text, metadata)
        elif format == "md":
            await self._save_as_markdown(file_path, clean_text, metadata)
        else:
            await self._save_as_txt(file_path, clean_text, metadata)
        
        return str(file_path)
    
    async def _save_as_txt(self, file_path: Path, text: str, metadata: Dict[str, Any]):
        """Сохраняет как текстовый файл"""
        header = self._create_file_header(metadata)
        async with aiofiles.open(file_path, 'w', encoding='utf-8') as f:
            await f.write(header)
            await f.write("\n" + "="*50 + "\n")
            await f.write(text)
    
    async def _save_as_json(self, file_path: Path, text: str, metadata: Dict[str, Any]):
        """Сохраняет как JSON файл"""
        data = {
            "metadata": metadata,
            "content": text,
            "extracted_at": datetime.now().isoformat()
        }
        async with aiofiles.open(file_path, 'w', encoding='utf-8') as f:
            await f.write(json.dumps(data, ensure_ascii=False, indent=2))
    
    async def _save_as_markdown(self, file_path: Path, text: str, metadata: Dict[str, Any]):
        """Сохраняет как Markdown файл"""
        header = self._create_file_header(metadata)
        md_content = f"# {metadata.get('title', 'Extracted Text')}\n\n"
        md_content += f"**URL**: {metadata.get('url', 'N/A')}\n\n"
        md_content += f"**Extracted**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        md_content += "## Content\n\n"
        md_content += text
        
        async with aiofiles.open(file_path, 'w', encoding='utf-8') as f:
            await f.write(md_content)
    
    def _create_file_header(self, metadata: Dict[str, Any]) -> str:
        """Создает заголовок для файла"""
        header = []
        header.append("UNIVERSITY WEB SCRAPER EXTRACTION")
        header.append("=" * 40)
        header.append(f"URL: {metadata.get('url', 'N/A')}")
        header.append(f"Title: {metadata.get('title', 'N/A')}")
        header.append(f"Status Code: {metadata.get('status_code', 'N/A')}")
        header.append(f"Extracted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        header.append("=" * 40)
        return "\n".join(header)
    
    def _create_safe_filename(self, url: str) -> str:
        """Создает безопасное имя файла из URL"""
        # Убираем протокол и www
        clean_url = url.replace('https://', '').replace('http://', '').replace('www.', '')
        # Заменяем недопустимые символы
        for char in ['/', '\\', '?', ':', '*', '"', '<', '>', '|']:
            clean_url = clean_url.replace(char, '_')
        # Обрезаем длину
        if len(clean_url) > 100:
            clean_url = clean_url[:100]
        return clean_url
    
    def get_task_files(self, task_id: str) -> list:
        """Возвращает список файлов для задачи"""
        task_folder = self.base_path / task_id
        if not task_folder.exists():
            return []
        
        return [str(f) for f in task_folder.iterdir() if f.is_file()]
    
    async def read_file_content(self, file_path: str) -> Optional[str]:
        """Читает содержимое файла"""
        try:
            async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
                return await f.read()
        except Exception:
            return None

# Глобальный экземпляр менеджера файлов
file_manager = FileManager()