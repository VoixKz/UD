from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal
from shared.file_manager import file_manager
import aiofiles
import scrapy
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
import asyncio
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

# Добавляем пути для импортов
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from scrapy_crawler.spiders.university_spider import UniversitySpider
from shared.text_cleaner import TextCleaner

app = FastAPI(
    title="University Web Scraper API",
    description="API для извлечения чистого текста с веб-сайтов университетов",
    version="1.0.0"
)

# In-memory storage для результатов (в продакшене используйте БД)
scraping_results = {}

class ScrapeRequest(BaseModel):
    urls: List[str]
    timeout: Optional[int] = 30
    save_to_file: Optional[bool] = False  # Новый параметр!
    file_format: Optional[str] = Field(default="txt", pattern="^(txt|json|md)$")
    include_metadata: Optional[bool] = True

class FileInfo(BaseModel):
    file_path: str
    url: str
    size: int
    format: str
    created_at: str

class ScrapeResultWithFiles(BaseModel):
    url: str
    title: Optional[str]
    clean_text: Optional[str]
    status_code: Optional[int]
    error: Optional[str]
    timestamp: str
    saved_files: List[FileInfo] = []  # Информация о сохраненных файлах

class ScrapeResponse(BaseModel):
    task_id: str
    status: str
    message: str
    urls_count: int

class ScrapeResult(BaseModel):
    url: str
    title: Optional[str]
    clean_text: Optional[str]
    status_code: Optional[int]
    error: Optional[str]
    timestamp: str

class TaskStatus(BaseModel):
    task_id: str
    status: str  # pending, running, completed, failed
    results: List[ScrapeResult]
    total_urls: int
    processed_urls: int
    started_at: str
    completed_at: Optional[str]

def run_spider(task_id: str, urls: List[str], save_to_file: bool = False, 
               file_format: str = "txt", include_metadata: bool = True):
    """Запускает Scrapy spider в отдельном процессе"""
    try:
        settings = get_project_settings()
        settings.setmodule('scrapy_crawler.settings')
        
        process = CrawlerProcess(settings)
        
        # Колбэк для сохранения результатов
        def collect_results(item, response, spider):
            if task_id not in scraping_results:
                scraping_results[task_id] = {
                    'status': 'running', 
                    'results': [],
                    'started_at': datetime.now().isoformat(),
                    'save_to_file': save_to_file,
                    'file_format': file_format
                }
            
            result = {
                'url': item['url'],
                'title': item.get('title'),
                'clean_text': item.get('clean_text'),
                'status_code': item.get('status_code'),
                'timestamp': datetime.now().isoformat(),
                'saved_files': []
            }
            
            # Сохраняем в файл если нужно
            if save_to_file and item.get('clean_text'):
                metadata = {
                    'url': item['url'],
                    'title': item.get('title'),
                    'status_code': item.get('status_code'),
                    'task_id': task_id
                }
                
                # Сохраняем файл (синхронно, т.к. в колбэке Scrapy)
                file_path = asyncio.run(
                    file_manager.save_scraped_text(
                        url=item['url'],
                        clean_text=item['clean_text'],
                        metadata=metadata,
                        task_id=task_id,
                        format=file_format
                    )
                )
                
                # Добавляем информацию о файле в результат
                file_info = {
                    'file_path': file_path,
                    'url': item['url'],
                    'size': os.path.getsize(file_path) if os.path.exists(file_path) else 0,
                    'format': file_format,
                    'created_at': datetime.now().isoformat()
                }
                result['saved_files'].append(file_info)
            
            scraping_results[task_id]['results'].append(result)
            scraping_results[task_id]['processed_urls'] = len(scraping_results[task_id]['results'])
        
        # Запуск spider с кастомными настройками
        deferred = process.crawl(
            UniversitySpider, 
            urls=urls
        )
        
        # Добавляем колбэк для сбора результатов
        deferred.addCallback(lambda _: mark_task_completed(task_id))
        
        process.start()
        
    except Exception as e:
        scraping_results[task_id] = {
            'status': 'failed',
            'error': str(e),
            'completed_at': datetime.now().isoformat()
        }

def mark_task_completed(task_id: str):
    """Отмечает задачу как завершенную"""
    if task_id in scraping_results:
        scraping_results[task_id]['status'] = 'completed'
        scraping_results[task_id]['completed_at'] = datetime.now().isoformat()

@app.post("/scrape", response_model=ScrapeResponse)
async def scrape_websites(request: ScrapeRequest, background_tasks: BackgroundTasks):
    """Эндпоинт для запуска сканирования веб-сайтов"""
    task_id = str(uuid.uuid4())
    
    # Инициализируем запись задачи
    scraping_results[task_id] = {
        'status': 'pending',
        'results': [],
        'total_urls': len(request.urls),
        'processed_urls': 0,
        'started_at': datetime.now().isoformat(),
        'completed_at': None,
        'save_to_file': request.save_to_file,
        'file_format': request.file_format
    }
    
    # Запускаем spider в фоне
    background_tasks.add_task(
        run_spider, 
        task_id, 
        request.urls, 
        request.save_to_file, 
        request.file_format,
        request.include_metadata
    )
    
    message = f"Scraping started for {len(request.urls)} URLs"
    if request.save_to_file:
        message += f" (saving as {request.file_format} files)"
    
    return ScrapeResponse(
        task_id=task_id,
        status="started",
        message=message,
        urls_count=len(request.urls)
    )

# Обновляем эндпоинт /scrape-simple
@app.post("/scrape-simple")
async def scrape_simple(
    urls: List[str],
    save_to_file: bool = False,
    file_format: str = "txt"
):
    """Простой синхронный эндпоинт для быстрого сканирования"""
    try:
        settings = get_project_settings()
        settings.setmodule('scrapy_crawler.settings')
        
        results = []
        task_id = str(uuid.uuid4())
        
        def collect_item(item):
            result_data = {
                'url': item['url'],
                'title': item.get('title'),
                'clean_text': item.get('clean_text'),
                'status_code': item.get('status_code'),
                'saved_files': []
            }
            
            # Сохраняем в файл если нужно
            if save_to_file and item.get('clean_text'):
                metadata = {
                    'url': item['url'],
                    'title': item.get('title'),
                    'status_code': item.get('status_code'),
                    'task_id': task_id
                }
                
                # Сохраняем файл
                file_path = asyncio.run(
                    file_manager.save_scraped_text(
                        url=item['url'],
                        clean_text=item['clean_text'],
                        metadata=metadata,
                        task_id=task_id,
                        format=file_format
                    )
                )
                
                file_info = {
                    'file_path': file_path,
                    'url': item['url'],
                    'size': os.path.getsize(file_path) if os.path.exists(file_path) else 0,
                    'format': file_format,
                    'created_at': datetime.now().isoformat()
                }
                result_data['saved_files'].append(file_info)
            
            results.append(result_data)
        
        process = CrawlerProcess(settings)
        process.crawl(UniversitySpider, urls=urls)
        
        # Запускаем и ждем завершения
        process.start(stop_after_crawl=True)
        
        return {
            "status": "completed",
            "task_id": task_id,
            "results": results,
            "total_urls": len(urls),
            "processed_urls": len(results),
            "save_to_file": save_to_file,
            "file_format": file_format
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scraping failed: {str(e)}")

# Добавляем новые эндпоинты для работы с файлами
@app.get("/task/{task_id}/files")
async def get_task_files(task_id: str):
    """Получить список файлов для задачи"""
    if task_id not in scraping_results:
        raise HTTPException(status_code=404, detail="Task not found")
    
    files = file_manager.get_task_files(task_id)
    return {
        "task_id": task_id,
        "files_count": len(files),
        "files": files
    }

@app.get("/files/{task_id}/{filename:path}")
async def download_file(task_id: str, filename: str):
    """Скачать конкретный файл"""
    file_path = file_manager.base_path / task_id / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type='text/plain'
    )

@app.get("/task/{task_id}/content")
async def get_task_content(task_id: str):
    """Получить содержимое всех файлов задачи"""
    if task_id not in scraping_results:
        raise HTTPException(status_code=404, detail="Task not found")
    
    files = file_manager.get_task_files(task_id)
    contents = []
    
    for file_path in files:
        content = await file_manager.read_file_content(file_path)
        contents.append({
            "file_path": file_path,
            "content": content,
            "size": os.path.getsize(file_path) if os.path.exists(file_path) else 0
        })
    
    return {
        "task_id": task_id,
        "files_count": len(contents),
        "contents": contents
    }

@app.get("/task/{task_id}", response_model=TaskStatus)
async def get_task_status(task_id: str):
    """Проверка статуса задачи"""
    if task_id not in scraping_results:
        raise HTTPException(status_code=404, detail="Task not found")
    
    task_data = scraping_results[task_id]
    
    return TaskStatus(
        task_id=task_id,
        status=task_data['status'],
        results=task_data.get('results', []),
        total_urls=task_data['total_urls'],
        processed_urls=task_data.get('processed_urls', 0),
        started_at=task_data['started_at'],
        completed_at=task_data.get('completed_at')
    )

@app.get("/")
async def root():
    return {"message": "University Web Scraper API", "status": "running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)