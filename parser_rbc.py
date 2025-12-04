import requests
from bs4 import BeautifulSoup
import json
from sql_active import *
import time
import os
import datetime
from logger import *

# Русские буквы
RUL = [
    'А', 'Б', 'В', 'Г', 'Д', 'Е', 'Ё', 'Ж', 'З', 'И', 'Й',
    'К', 'Л', 'М', 'Н', 'О', 'П', 'Р', 'С', 'Т', 'У', 'Ф',
    'Х', 'Ц', 'Ч', 'Ш', 'Щ', 'Ъ', 'Ы', 'Ь', 'Э', 'Ю', 'Я'
]

RLL = [
    'а', 'б', 'в', 'г', 'д', 'е', 'ё', 'ж', 'з', 'и', 'й',
    'к', 'л', 'м', 'н', 'о', 'п', 'р', 'с', 'т', 'у', 'ф',
    'х', 'ц', 'ч', 'ш', 'щ', 'ъ', 'ы', 'ь', 'э', 'ю', 'я'
]


def parse_rbc_ekb():
    start_parsing("RBC Ekaterinburg")

    url = "https://ekb.rbc.ru/"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')
        news_block = soup.find('div', class_='js-news-feed-list')

        if not news_block:
            parsing_error(200, "блок js-news-feed-list не найден")
            return []

        links = news_block.find_all('a', href=True)

        news_list = []
        for i, link in enumerate(links, 1):
            try:
                title = link.get_text(strip=True)
                href = link['href']

                if href.startswith('/'):
                    href = f"https://ekb.rbc.ru{href}"

                if title == 'rbc.group' or href[8:11] in ['pro', 'rbc']:
                    continue

                htag = ''
                time_str = ''
                ln = len(title)

                # Обработка разных форматов заголовков
                if href[8:11] == 'edi':
                    # Специфичный формат для edi ссылок
                    index = -1
                    while htag[:3] != 'РБК':
                        htag = title[index] + htag
                        index -= 1
                    title = title[:index]
                else:
                    # Стандартная обработка
                    for j in range(-1, -ln, -1):
                        if title[j] in RUL:
                            htag = title[j:]
                            title = title[:j]
                            break

                # Разделяем хэштег и время
                if ',' in htag:
                    septag = htag.index(',')
                    time_str = htag[septag + 2:]
                    htag = htag[:septag]

                news_data = {
                    'title': title,
                    'url': href,
                    'hashtag': htag,
                    'time': f"{datetime.datetime.now().date()} {time_str}"
                }

                news_list.append(news_data)
                log_info(f"Ссылка {i} обработана успешно")

            except Exception as e:
                parsing_error(201, f"ошибка обработки ссылки {i}: {str(e)}")
                continue

        return news_list

    except requests.RequestException as e:
        parsing_error(100, f"ошибка HTTP: {str(e)}")
        return []
    except Exception as e:
        parsing_error(999, f"неожиданная ошибка: {str(e)}")
        return []


def parse_article_content(url):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }

    try:
        log_info(f"Парсинг контента статьи: {url}")
        response = requests.get(url, headers=headers)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        article_content = soup.find('div', class_='l-col-center-590 article__content')

        if not article_content:
            log_warning("Контент статьи не найден")
            return ""

        text_elements = article_content.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
        article_text = []

        for element in text_elements:
            text = element.get_text(strip=True)
            if text and len(text) > 10:
                if text == 'Читайте РБК вTelegram.':
                    break
                article_text.append(text)

        return "\n".join(article_text)

    except Exception as e:
        parsing_error(203, f"ошибка парсинга контента: {str(e)}")
        return ""


def parse_all_articles(news_list):

    for i, news in enumerate(news_list, 1):
        news['content'] = parse_article_content(news['url'])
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


def parse_and_save_news():

    news_list = parse_rbc_ekb()
    conn = db_act()

    if not news_list:
        log_warning("Новости не найдены")
        return

    start_action("Начало парсинга контента статей")
    full_news = parse_all_articles(news_list)

    start_action("Начало сохранения в базу данных")
    saved_count, skipped_count = save_news_to_database(conn, full_news)

    log_info(f"Пропущенно {skipped_count}")

if __name__ == "__main__":
    parse_and_save_news()