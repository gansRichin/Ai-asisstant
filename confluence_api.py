# confluence_api.py
import os
import requests
import json
from dotenv import load_dotenv

# Загружаем переменные из .env
load_dotenv()

# --- Настройки из переменных окружения ---
# Это безопаснее, чем хранить данные прямо в коде.
# Установите эти переменные в вашей системе или в Streamlit Cloud Secrets.
CONFLUENCE_BASE_URL = os.getenv("CONFLUENCE_BASE_URL")
API_TOKEN = os.getenv("CONFLUENCE_API_TOKEN")
EMAIL = os.getenv("CONFLUENCE_EMAIL")
SPACE_KEY = os.getenv("CONFLUENCE_SPACE_KEY")

# --- Проверка, что все необходимые переменные установлены ---
if not all([CONFLUENCE_BASE_URL, API_TOKEN, EMAIL, SPACE_KEY]):
    raise ValueError(
        "Ошибка: Одна или несколько переменных окружения для Confluence не установлены.\n"
        "Пожалуйста, установите: CONFLUENCE_BASE_URL, CONFLUENCE_API_TOKEN, CONFLUENCE_EMAIL, CONFLUENCE_SPACE_KEY"
    )


# --- Основные функции для работы с Confluence API ---

def check_page_exists(title: str) -> str | None:
    """
    Проверяет, существует ли страница с таким заголовком в пространстве.
    Возвращает ID страницы, если она существует, иначе None.
    """
    url = f"{CONFLUENCE_BASE_URL}/rest/api/content"
    params = {
        "title": title,
        "spaceKey": SPACE_KEY,
        "status": "current"
    }
    try:
        response = requests.get(url, params=params, auth=(EMAIL, API_TOKEN))
        response.raise_for_status()  # Вызовет исключение для ошибок 4xx/5xx
        results = response.json().get("results", [])
        if results:
            # Возвращаем ID первой найденной страницы
            return results[0].get("id")
        return None
    except requests.exceptions.RequestException as e:
        print(f"❌ Ошибка при проверке существования страницы: {e}")
        return None


def create_or_update_page(title: str, content: str) -> bool:
    """
    Создает новую страницу или обновляет существующую в Confluence.
    """
    page_id = check_page_exists(title)

    payload = {
        "type": "page",
        "title": title,
        "space": {"key": SPACE_KEY},
        "body": {
            "storage": {
                "value": content,
                "representation": "storage"  # Указываем, что контент в формате для хранения
            }
        }
    }

    headers = {"Content-Type": "application/json"}

    try:
        if page_id:
            # --- СТРАНИЦА СУЩЕСТВУЕТ: ОБНОВЛЯЕМ ---
            url = f"{CONFLUENCE_BASE_URL}/rest/api/content/{page_id}"

            # Чтобы обновить страницу, нужно указать новую версию
            current_version_url = f"{url}?expand=version"
            version_response = requests.get(current_version_url, auth=(EMAIL, API_TOKEN))
            version_response.raise_for_status()
            current_version = version_response.json().get("version", {}).get("number", 1)

            payload["version"] = {"number": current_version + 1}

            response = requests.put(url, json=payload, headers=headers, auth=(EMAIL, API_TOKEN))
            print(f"✅ Страница '{title}' успешно обновлена в Confluence.")
        else:
            # --- СТРАНИЦЫ НЕ СУЩЕСТВУЕТ: СОЗДАЕМ ---
            url = f"{CONFLUENCE_BASE_URL}/rest/api/content/"
            response = requests.post(url, json=payload, headers=headers, auth=(EMAIL, API_TOKEN))
            print(f"✅ Страница '{title}' успешно создана в Confluence.")

        response.raise_for_status()
        return True

    except requests.exceptions.RequestException as e:
        print(f"❌ Ошибка при создании/обновлении страницы '{title}': {e}")
        if e.response is not None:
            print(f"   Код статуса: {e.response.status_code}")
            try:
                # Пытаемся распечатать тело ответа в формате JSON для лучшей читаемости
                print(f"   Ответ сервера: {json.dumps(e.response.json(), indent=2)}")
            except json.JSONDecodeError:
                print(f"   Ответ сервера: {e.response.text}")
        return False


# --- Функция для удобного вызова из dashboard.py ---
def publish_to_confluence(title: str, content: str) -> bool:
    """
    Основная функция для публикации. Конвертирует Markdown в HTML и публикует.
    """
    print(f"Попытка публикации страницы '{title}' в пространство '{SPACE_KEY}'...")
    
    # Конвертируем Markdown в Confluence HTML
    from md_to_confluence import markdown_to_confluence_html
    html_content = markdown_to_confluence_html(content)
    
    return create_or_update_page(title, html_content)


# --- Пример использования для тестирования ---
if __name__ == '__main__':
    # Этот блок выполнится только при запуске файла напрямую
    test_title = "Тестовая страница от AI-аналитика"
    test_content = """
    h1. Тестовый контент

    Это страница была создана автоматически с помощью Python-скрипта.

    * Пункт 1
    * Пункт 2
    {code:python}
    print("Hello, Confluence!")
    {code}
    """

    success = publish_to_confluence(test_title, test_content)
    if success:
        print("\n🎉 Тест пройден успешно!")
    else:
        print("\n💥 Тест не удался. Проверьте настройки.")
