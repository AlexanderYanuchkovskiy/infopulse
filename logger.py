import datetime
import os


class ParserLogger:
    def __init__(self, log_file="parser.log"):
        """
        Инициализация логгера

        Args:
            log_file (str): путь к файлу логов
        """
        self.log_file = log_file
        self._ensure_log_directory()

    def _ensure_log_directory(self):
        """Создает директорию для логов если её нет"""
        log_dir = os.path.dirname(self.log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)

    def _write_log(self, message):
        """Записывает сообщение в лог-файл"""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_message = f"[{timestamp}] {message}"

        # Вывод в консоль
        print(log_message)

        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_message + '\n')
        except Exception as e:
            print(f"Ошибка записи в лог-файл: {e}")

    def start_parsing(self, source):
        """Логирует запуск парсинга источника"""
        self._write_log(f"запуск парсинга {source}")

    def start_action(self, active):
        self._write_log(f"старт: {active}")

    def parsing_error(self, error_code, description=""):
        """Логирует ошибку парсинга с кодом"""
        message = f"ошибка парсинга код {error_code}"
        if description:
            message += f" - {description}"
        self._write_log(message)

    def db_success(self, news_id):
        """Логирует успешное добавление новости в БД"""
        self._write_log(f"добавление в бд новости {news_id}")

    def db_error(self, news_id, error_code, description=""):
        """Логирует ошибку при добавлении новости в БД"""
        message = f"ошибка добавления в бд новости {news_id} код {error_code}"
        if description:
            message += f" - {description}"
        self._write_log(message)

    def db_skip(self, news_id, reason=""):
        """Логирует пропуск новости (дубликат)"""
        message = f"пропуск новости {news_id} - дубликат"
        if reason:
            message += f" ({reason})"
        self._write_log(message)

    def info(self, message):
        """Общее информационное сообщение"""
        self._write_log(f"инфо: {message}")

    def warning(self, message):
        """Предупреждение"""
        self._write_log(f"предупреждение: {message}")


logger = ParserLogger()

def start_parsing(source):
    """Запуск парсинга источника"""
    logger.start_parsing(source)


def parsing_error(error_code, description=""):
    """Ошибка парсинга"""
    logger.parsing_error(error_code, description)


def db_success(news_id):
    """Успешное добавление в БД"""
    logger.db_success(news_id)


def db_error(news_id, error_code, description=""):
    """Ошибка добавления в БД"""
    logger.db_error(news_id, error_code, description)


def db_skip(news_id, reason=""):
    """Пропуск новости"""
    logger.db_skip(news_id, reason)

def log_info(message):
    """Информационное сообщение"""
    logger.info(message)

def start_action(message):
    logger.start_action(message)

def log_warning(message):
    """Предупреждение"""
    logger.warning(message)


ERROR_CODES = {
    100: "ошибка HTTP запроса",
    101: "таймаут соединения",
    102: "неверный URL",

    200: "не найден блок новостей",
    201: "ошибка парсинга заголовка",
    202: "ошибка извлечения ссылки",
    203: "ошибка извлечения контента",

    300: "ошибка подключения к БД",
    301: "ошибка SQL запроса",
    302: "нарушение уникальности",
    303: "ошибка коммита транзакции",

    400: "ошибка создания директории",
    401: "ошибка записи файла",
    402: "ошибка чтения файла",
}


def get_error_description(error_code):
    return ERROR_CODES.get(error_code, "неизвестная ошибка")