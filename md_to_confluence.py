#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Конвертер Markdown в Confluence HTML"""

def markdown_to_confluence_html(markdown_text: str) -> str:
    """
    Конвертирует Markdown в Confluence Storage Format (HTML).
    Поддерживает базовые элементы: заголовки, списки, жирный текст.
    """
    html = markdown_text
    
    # Заголовки
    html = html.replace("# ", "<h1>").replace("\n", "</h1>\n", 1)
    html = html.replace("## ", "<h2>").replace("\n", "</h2>\n", 1)
    html = html.replace("### ", "<h3>").replace("\n", "</h3>\n", 1)
    
    # Жирный текст
    import re
    html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
    
    # Списки
    lines = html.split('\n')
    result = []
    in_list = False
    
    for line in lines:
        if line.strip().startswith('- '):
            if not in_list:
                result.append('<ul>')
                in_list = True
            result.append(f'<li>{line.strip()[2:]}</li>')
        else:
            if in_list:
                result.append('</ul>')
                in_list = False
            result.append(line)
    
    if in_list:
        result.append('</ul>')
    
    html = '\n'.join(result)
    
    # Горизонтальная линия
    html = html.replace('---', '<hr/>')
    
    # Параграфы
    html = html.replace('\n\n', '</p><p>')
    html = '<p>' + html + '</p>'
    
    # Очистка пустых параграфов
    html = html.replace('<p></p>', '')
    html = html.replace('<p> </p>', '')
    
    return html


if __name__ == '__main__':
    # Тест
    test_md = """
# Business Requirements Document

**Время формирования:** 2025-11-26 05:10

**Цель:** автоматизировать процесс выдачи потребительских кредитов физическим лицам
**Scope:** мобильный банк, веб-банк и внутренняя CRM-система
**Бизнес-правила:** 
- проверка кредитной истории обязательна
- максимальная сумма кредита 5 млн тенге
- срок рассмотрения заявки не более 1 часа
- все операции должны логироваться

**KPI:** время одобрения кредита менее 30 минут, процент одобренных заявок не менее 60%, количество обработанных заявок в день не менее 200
**Артефакты:** Use Case диаграмма, BPMN процесса кредитования, User Stories для клиента и сотрудника банка

---

**Примечание:** некоторые поля могут быть пустыми — проверьте чек-лист ниже и заполните недостающие данные.
    """
    
    html = markdown_to_confluence_html(test_md)
    print("=" * 60)
    print("CONFLUENCE HTML:")
    print("=" * 60)
    print(html)
