from bs4 import BeautifulSoup
import re
from typing import Optional

class TextCleaner:
    @staticmethod
    def clean_html(html_content: str) -> str:
        """
        Очищает HTML от скриптов, стилей и лишних тегов, 
        оставляя только читаемый текст
        """
        if not html_content:
            return ""
            
        soup = BeautifulSoup(html_content, 'lxml')
        
        # Удаляем ненужные теги
        for element in soup(["script", "style", "nav", "header", "footer", 
                           "meta", "link", "button", "form", "iframe"]):
            element.decompose()
            
        # Удаляем элементы с классами, указывающими на навигацию/рекламу
        unwanted_classes = ['nav', 'navbar', 'menu', 'sidebar', 'advertisement', 
                          'ad', 'banner', 'header', 'footer', 'cookie']
        for class_name in unwanted_classes:
            for element in soup.find_all(class_=re.compile(class_name, re.I)):
                element.decompose()
                
        # Получаем текст
        text = soup.get_text()
        
        # Очищаем и форматируем текст
        cleaned_text = TextCleaner._clean_text(text)
        
        return cleaned_text
    
    @staticmethod
    def _clean_text(text: str) -> str:
        """Дополнительная очистка текста"""
        # Заменяем множественные пробелы и переносы
        text = re.sub(r'\s+', ' ', text)
        
        # Удаляем лишние пробелы в начале/конце строк
        text = '\n'.join(line.strip() for line in text.split('\n') if line.strip())
        
        # Удаляем специальные символы, но сохраняем пунктуацию
        text = re.sub(r'[^\w\s\.\,\!\?\-\:\;\(\)\@\#\$\%\&\*\+\=\[\]\'\"]', ' ', text)
        
        return text.strip()
    
    @staticmethod
    def extract_body_text(html_content: str) -> str:
        """Извлекает текст только из body"""
        soup = BeautifulSoup(html_content, 'lxml')
        body = soup.find('body')
        if body:
            return TextCleaner.clean_html(str(body))
        return TextCleaner.clean_html(html_content)