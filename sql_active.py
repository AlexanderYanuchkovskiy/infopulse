import sqlite3
from datetime import datetime

class db_act():

    def __init__(self):
        self.conn = sqlite3.connect('news.db')

    def db_commit(self):
        self.conn.commit()

    def insert_hashtag(self, name):
        self.cursor = self.conn.cursor()
        self.cursor.execute('INSERT INTO Hashtags (name) VALUES (?)',
                            (name, ))
        self.temp_hashrag_id = self.cursor.lastrowid
        return self.temp_hashrag_id

    def insert_news(self, title, url, at):
        self.cursor = self.conn.cursor()
        self.cursor.execute('INSERT INTO News (title, source_url, published_at) VALUES (?, ?, ?)',
                            (title, url, at, ))
        self.temp_news_id = self.cursor.lastrowid

        return self.cursor.lastrowid

    def insert_nh(self):
        self.cursor = self.conn.cursor()
        self.cursor.execute('INSERT INTO NewsHashtags (news_id, hashtag_id) VALUES (?, ?)',
                            (self.temp_news_id, self.temp_hashrag_id[0]))
        return self.cursor.lastrowid

    def insert_user(self, username, email, password):
        self.cursor = self.conn.cursor()
        self.cursor.execute(
                "INSERT INTO Users (username, email, password_hash) VALUES (?, ?, ?)",
                (username, email, password, )
            )

    def add_news_view(self, user_id, news_id, at):
        self.cursor = self.conn.cursor()

        try:
            self.cursor.execute('''
            INSERT INTO UserNewsViews (user_id, news_id, viewed_at)
            VALUES (?, ?, ?)
        ''', (user_id, news_id, at))

            self.cursor.execute("""
                SELECT hashtag_id 
                FROM NewsHashtags 
                WHERE news_id = ?
            """, (news_id,))

            hashtags = self.cursor.fetchall()

            for hashtag in hashtags:
                hashtag_id = hashtag[0]
                self.cursor.execute("""
                    INSERT INTO UserPreferences (user_id, hashtag_id, view_count)
                    VALUES (?, ?, 1)
                    ON CONFLICT(user_id, hashtag_id)
                    DO UPDATE SET view_count = view_count + 1
                """, (user_id, hashtag_id))

            self.conn.commit()

            return True

        except Exception as e:
            self.conn.rollback()
            print(f"Ошибка при добавлении просмотра: {e}")
            return False

    def check_hashtag(self, name):
        self.cursor = self.conn.cursor()
        self.cursor.execute("SELECT hashtag_id FROM Hashtags WHERE name = ?", (name,))
        self.temp_hashrag_id = self.cursor.fetchone()
        return self.temp_hashrag_id

    def check_news(self, title, url):
        self.cursor = self.conn.cursor()
        self.cursor.execute("SELECT news_id FROM News WHERE title = ? OR source_url = ?",
        (title, url))
        result = self.cursor.fetchone()
        return result[0] if result else None

    def check_exist_user(self, username, email):
        self.cursor = self.conn.cursor()
        self.cursor.execute("SELECT user_id FROM Users WHERE username = ? OR email = ?",
                         (username, email))
        return self.cursor.fetchone()

    def login(self, username, password):
        self.cursor = self.conn.cursor()
        self.cursor.execute("SELECT user_id, username, email FROM Users WHERE username = ? AND password_hash = ?",
            (username, password)
        )
        return self.cursor.fetchone()

    def get_user_preferences_and_news1(self, user_id, page=1, limit=10):

        self.cursor = self.conn.cursor()

        self.cursor.execute("""
            SELECT hashtag_id, view_count 
            FROM UserPreferences 
            WHERE user_id = ?
        """, (user_id,))

        preferences = self.cursor.fetchall()

        if not preferences:
            return self.get_all_news(page)

        total_views = sum(view_count for _, view_count in preferences)
        normalized_preferences = {
            hashtag_id: view_count / total_views
            for hashtag_id, view_count in preferences
        }

        offset = (page - 1) * limit

        req = self.cursor.execute('''SELECT seq from sqlite_sequence where name="News"''')
        count_news = req.fetchone()

        # return {
        #     'user_id': user_id,
        #     'preferences': normalized_preferences
        # }
        return count_news

    def get_user_preferences_and_news(self, user_id, page=1, limit=10):
        """Получение персонализированных новостей на основе предпочтений пользователя
        Возвращает: список кортежей (news_id, title, published_at, hashtag)"""

        self.cursor = self.conn.cursor()

        # 1. Получаем предпочтения пользователя
        self.cursor.execute("""
            SELECT hashtag_id, view_count
            FROM UserPreferences 
            WHERE user_id = ?
            ORDER BY view_count DESC
        """, (user_id,))

        preferences = self.cursor.fetchall()

        # Если нет предпочтений - возвращаем все новости
        if not preferences:
            return self.get_all_news(page)


        total_views = sum(view_count for _, view_count in preferences)
        normalized_preferences = {
            hashtag_id: view_count / total_views
            for hashtag_id, view_count in preferences
        }


        # 3. Получаем ID и названия предпочтительных тегов
        preferred_hashtag_ids = list(normalized_preferences.keys())

        # Получаем названия тегов для удобства
        placeholders = ','.join(['?'] * len(preferred_hashtag_ids))
        self.cursor.execute(f"""
            SELECT hashtag_id, name 
            FROM Hashtags
            WHERE hashtag_id IN ({placeholders})
        """, preferred_hashtag_ids)

        hashtag_names = {row[0]: row[1] for row in self.cursor.fetchall()}

        # 4. Получаем просмотренные новости пользователя (чтобы исключить их)
        self.cursor.execute("""
            SELECT DISTINCT news_id 
            FROM UserNewsViews 
            WHERE user_id = ?
        """, (user_id,))

        viewed_news_ids = [row[0] for row in self.cursor.fetchall()]

        # 5. Получаем все новости с их тегами для оценки
        self.cursor.execute("""
            SELECT 
                n.news_id,
                n.title,
                n.published_at,
                GROUP_CONCAT(DISTINCT nh.hashtag_id) as hashtag_ids
            FROM News n
            LEFT JOIN NewsHashtags nh ON n.news_id = nh.news_id
            GROUP BY n.news_id
            HAVING n.news_id NOT IN ({})
            ORDER BY n.published_at DESC
            LIMIT 100  -- Ограничиваем для производительности
        """.format(','.join(['?'] * len(viewed_news_ids)) if viewed_news_ids else '0'),
                            viewed_news_ids if viewed_news_ids else [])

        all_news = self.cursor.fetchall()

        # 6. Оцениваем каждую новость и сортируем
        scored_news = []

        for news_id, title, published_at, hashtag_ids_str in all_news:
            # Парсим теги новости
            if hashtag_ids_str:
                news_hashtag_ids = [int(hid) for hid in hashtag_ids_str.split(',')]
            else:
                news_hashtag_ids = []

            # Вычисляем оценку релевантности
            relevance_score = 0.0

            for hashtag_id in news_hashtag_ids:
                if hashtag_id in normalized_preferences:
                    relevance_score += normalized_preferences[hashtag_id]

            # Нормализуем по количеству тегов новости
            if news_hashtag_ids:
                relevance_score /= len(news_hashtag_ids)

            # Фактор новизны
            try:
                publish_date = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
                days_old = (datetime.now() - publish_date).days
                recency_factor = max(0, 1 - (days_old / 30))
            except:
                recency_factor = 0.5

            # Итоговая оценка
            final_score = relevance_score * 0.7 + recency_factor * 0.3

            # Определяем основной тег для отображения
            main_hashtag = "Рекомендация"
            for hashtag_id in news_hashtag_ids:
                if hashtag_id in normalized_preferences:
                    main_hashtag = hashtag_names.get(hashtag_id, "Рекомендация")
                    break

            scored_news.append((news_id, title, published_at, main_hashtag, final_score))

        # 7. Сортируем по оценке и применяем пагинацию
        scored_news.sort(key=lambda x: x[4], reverse=True)

        # Применяем пагинацию
        offset = (page - 1) * limit
        paginated_news = scored_news[offset:offset + limit]

        # 8. Форматируем результат (убираем score из финального результата)
        result = [(news_id, title, published_at, hashtag)
                  for news_id, title, published_at, hashtag, _ in paginated_news]

        return result

    def get_all_news1(self, page=1):

        self.cursor = self.conn.cursor()

        offset = (page - 1) * 10
        self.cursor.execute("""
            SELECT news_id, published_at 
            FROM News 
            ORDER BY published_at DESC 
            LIMIT 10 OFFSET ?
        """, (offset,))

        news_list = self.cursor.fetchall()
        result_text = []

        for news in news_list:
            news_id = news[0]

            self.cursor.execute("""
                SELECT h.hashtag_id 
                FROM NewsHashtags nh
                JOIN Hashtags h ON nh.hashtag_id = h.hashtag_id
                WHERE nh.news_id = ?
                LIMIT 1
            """, (news_id,))
            hashtag_result = self.cursor.fetchone()
            temp_hashtag = hashtag_result[0] if hashtag_result else None

            self.cursor.execute("SELECT title, published_at FROM News WHERE news_id = ?", (news_id,))
            temp_new = self.cursor.fetchone()

            temp_tag = None
            if temp_hashtag:
                self.cursor.execute("SELECT name FROM Hashtags WHERE hashtag_id = ?", (temp_hashtag,))
                temp_tag_result = self.cursor.fetchone()
                temp_tag = temp_tag_result[0] if temp_tag_result else None

            result_text.append((news, temp_new, temp_tag))

        return result_text

    def get_all_news(self, page: int = 1):
        """Получение новостей по тегу"""
        self.cursor = self.conn.cursor()
        offset = (page - 1) * 10
        self.cursor.execute("""
            SELECT 
                n.news_id,
                n.title,
                n.published_at,
                h.name as hashtag
            FROM News n
            JOIN NewsHashtags nh ON n.news_id = nh.news_id
            JOIN Hashtags h ON nh.hashtag_id = h.hashtag_id
            ORDER BY n.published_at DESC
            LIMIT 10 OFFSET ?
        """, (offset,))

        return self.cursor.fetchall()

    def get_news_by_tag(self, hashtag_name: str, page: int = 1):
        """Получение новостей по тегу"""
        self.cursor = self.conn.cursor()
        offset = (page - 1) * 10
        self.cursor.execute("""
            SELECT 
                n.news_id,
                n.title,
                n.published_at,
                h.name as hashtag
            FROM News n
            JOIN NewsHashtags nh ON n.news_id = nh.news_id
            JOIN Hashtags h ON nh.hashtag_id = h.hashtag_id
            WHERE h.name = ?
            ORDER BY n.published_at DESC
            LIMIT 10 OFFSET ?
        """, (hashtag_name,offset,))

        return self.cursor.fetchall()

    def db_close(self):
        self.conn.close()