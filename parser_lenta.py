import requests
from bs4 import BeautifulSoup
import time
import re
import datetime
import os
from sql_active import *
from logger import *


def parse_lenta_news():
    """
    Парсит новости с lenta.ru и разделяет заголовки формата 'текстЧЧ:ССхэштег'
    """
    start_parsing("Lenta.ru")

    url = "https://lenta.ru/parts/news/"

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        news_wrap = soup.find('div', class_='parts-page__wrap')
        if not news_wrap:
            parsing_error(200, "блок parts-page__wrap не найден")
            return []

        news_body = news_wrap.find('ul', class_='parts-page__body _parts-news')
        if not news_body:
            parsing_error(200, "блок parts-page__body _parts-news не найден")
            return []

        news_items = news_body.find_all('li')

        news_list = []

        for i, item in enumerate(news_items, 1):
            links = item.find_all('a', href=True)

            for j, link in enumerate(links, 1):
                title = link.get_text(strip=True)
                href = link['href']

                if href.startswith('/'):
                    href = f"https://lenta.ru{href}"

                if not title or 'lenta.ru' in title:
                    continue

                parsed_data = parse_lenta_title(title)

                news_data = {
                    'title': parsed_data['text'],
                    'time': f"{datetime.datetime.now().date()} {parsed_data['time']}",
                    'hashtag': parsed_data['hashtag'],
                    'url': href,
                }

                news_list.append(news_data)

        return news_list

    except requests.RequestException as e:
        parsing_error(100, f"ошибка HTTP: {str(e)}")
        return []
    except Exception as e:
        parsing_error(999, f"неожиданная ошибка: {str(e)}")
        return []


def parse_lenta_title(title):
    result = {
        'text': title,
        'time': '',
        'hashtag': ''
    }

    time_pattern = r'(\d{1,2}:\d{2})'
    time_match = re.search(time_pattern, title)

    if time_match:
        time_str = time_match.group(1)
        time_pos = time_match.start()

        text_part = title[:time_pos].strip()

        remainder = title[time_pos + len(time_str):].strip()

        hashtag_part = remainder

        if hashtag_part:
            if hashtag_part[0] in [' ', ',', '.', '-', '–']:
                hashtag_part = hashtag_part[1:].strip()

        result['text'] = text_part
        result['time'] = time_str
        result['hashtag'] = hashtag_part


    return result


def parse_lenta_title_advanced(title):
    title = re.sub(r'\s+', ' ', title).strip()

    patterns = [
        r'^(.*?)\s*(\d{1,2}:\d{2})\s*(.*)$',
        r'^(.*?)\s*(\d{1,2}:\d{2})\s*$',
        r'^(.*?)\s*[-–—]\s*(\d{1,2}:\d{2})\s*(.*)$'
    ]

    for pattern in patterns:
        match = re.match(pattern, title)
        if match:
            groups = match.groups()
            if len(groups) == 3:
                return {
                    'text': groups[0].strip(),
                    'time': groups[1].strip(),
                    'hashtag': groups[2].strip()
                }
            elif len(groups) == 2:
                return {
                    'text': groups[0].strip(),
                    'time': groups[1].strip(),
                    'hashtag': ''
                }

    return {
        'text': title,
        'time': '',
        'hashtag': ''
    }


def parse_lenta_article_content(url):
    """
    Парсит контент статьи с lenta.ru с правильной обработкой ссылок внутри текста
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        article_content = soup.find('div', class_='topic-body__content')

        if not article_content:
            article_content = soup.find('article') or soup.find('div', class_='text')
            if not article_content:
                log_warning("Контент статьи не найден")
                return ""

        # Извлекаем текст из всех параграфов с правильной обработкой ссылок
        text_elements = article_content.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
        article_text = []

        for element in text_elements:
            text = process_element_with_links(element)
            if text and len(text) > 10:  # Фильтруем слишком короткие тексты
                article_text.append(text)

        return "\n".join(article_text)

    except requests.RequestException as e:
        parsing_error(100, f"ошибка HTTP при парсинге контента: {str(e)}")
        return ""
    except Exception as e:
        parsing_error(203, f"ошибка парсинга контента: {str(e)}")
        return ""


def process_element_with_links(element):
    """Обрабатывает элемент с правильным извлечением текста из ссылок"""
    text_parts = []

    for content in element.contents:
        if isinstance(content, str):
            text_parts.append(content.strip())
        elif content.name in ['a', 'span', 'strong', 'em']:
            tag_text = content.get_text(separator=' ', strip=True)
            if tag_text:
                text_parts.append(tag_text)
        elif hasattr(content, 'get_text'):
            tag_text = content.get_text(separator=' ', strip=True)
            if tag_text:
                text_parts.append(tag_text)

    result = ' '.join(part for part in text_parts if part)

    result = re.sub(r'\s+', ' ', result).strip()

    return result


def parse_lenta_full():

    news_list = parse_lenta_news()

    if not news_list:
        log_warning("Новости с lenta.ru не найдены")
        return []

    for i, news in enumerate(news_list, 1):
        log_info(f"Парсим статью {i}/{len(news_list)}: {news['title'][:50]}...")
        news['content'] = parse_lenta_article_content(news['url'])
        time.sleep(0.5)

    return news_list


def get_or_create_hashtag(conn, hashtag_name):
    if not hashtag_name:
        return None

    try:
        result = conn.check_hashtag(hashtag_name)

        if result is not None:
            return result[0]
        else:
            hashtag_id = conn.insert_hashtag(hashtag_name)
            return hashtag_id

    except Exception as e:
        parsing_error(301, f"ошибка работы с хэштегом код 1 '{hashtag_name}': {str(e)}")
        return None

def save_content_to_file(content, news_id):
    os.makedirs('data', exist_ok=True)

    filename = f'data/post{news_id}.txt'
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(content)
        return filename
    except Exception as e:
        parsing_error(401, f"ошибка сохранения файла {filename}: {e}")
        return None

def save_news_to_database(conn, news_list):
    saved_count = 0
    skipped_count = 0


    for news in news_list:
        if news['title'] == 'Показать ещеЗагрузка':
            log_info('continue')
        url = news.get('url', 'unknown')

        try:
            existing_news_id = conn.check_news(news['title'], news['url'])

            if existing_news_id:
                db_skip(url, f"дубликат ID {existing_news_id}")
                skipped_count += 1
                continue

            news_id = conn.insert_news(news['title'], news['url'], news.get('time', ''))

            if news.get('content'):
                file_path = save_content_to_file(news['content'], news_id)

            if news.get('hashtag'):
                hashtag_id = get_or_create_hashtag(conn, news['hashtag'])

                if hashtag_id:
                    try:
                        conn.insert_nh()
                    except Exception as e:
                        parsing_error(301, f"ошибка связи новости с хэштегом код 2: {str(e)}")
                else:
                    log_warning(f"Не удалось создать связь для новости {news_id}")
            else:
                log_warning(f"Не удалось создать связь для новости {news_id}")

            conn.db_commit()
            db_success(news_id)
            saved_count += 1

        except Exception as e:
            conn.conn.rollback()
            db_error(url, 301, f"ошибка сохранения: {str(e)}")

    conn.db_close()
    return saved_count, skipped_count

def save_lenta_news_to_database():
    news_list = parse_lenta_full()
    conn = db_act()

    if news_list:
        saved_count, skipped_count = save_news_to_database(conn, news_list)

        log_info(f"Пропущено: {skipped_count}")

        return saved_count
    else:
        log_warning("Не удалось получить новости с lenta.ru")
        return 0


if __name__ == "__main__":
    save_lenta_news_to_database()