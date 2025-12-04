import flet as ft
import hashlib
import sqlite3
from typing import Optional, Tuple


class AuthApp:
    def __init__(self):
        self.page = None
        self.current_user: Optional[dict] = None

    def hash_password(self, password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()

    def validate_email(self, email: str) -> bool:
        import re
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None

    def get_db_connection(self):
        """Создает новое соединение с БД в текущем потоке"""
        from sql_active import db_act
        return db_act()

    def register_user(self, username: str, email: str, password: str) -> Tuple[bool, str]:
        db = self.get_db_connection()
        try:
            # Проверяем существующего пользователя
            exi_user = db.check_exist_user(username, email)

            if exi_user:
                return False, "Пользователь с таким именем или email уже существует"

            # Хэшируем пароль
            password_hash = self.hash_password(password)

            # Сохраняем пользователя в БД
            db.insert_user(username, email, password_hash)
            db.db_commit()

            return True, "Регистрация успешна!"

        except Exception as e:
            return False, f"Ошибка при регистрации: {str(e)}"
        finally:
            db.db_close()

    def login_user(self, username: str, password: str) -> Tuple[bool, str]:
        db = self.get_db_connection()
        try:
            # Хэшируем пароль
            password_hash = self.hash_password(password)

            # Проверяем пользователя в БД
            user = db.login(username, password_hash)

            if user:
                self.current_user = {
                    'user_id': user[0],
                    'username': user[1],
                    'email': user[2]
                }
                return True, "Вход выполнен успешно!"
            else:
                return False, "Неверное имя пользователя или пароль"

        except Exception as e:
            return False, f"Ошибка при входе: {str(e)}"
        finally:
            db.db_close()

    def main(self, page: ft.Page):
        self.page = page
        page.title = "Новостной агрегатор"
        page.theme_mode = ft.ThemeMode.LIGHT
        page.padding = 20
        page.vertical_alignment = ft.MainAxisAlignment.CENTER
        page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

        # Элементы интерфейса
        self.username_field = ft.TextField(
            label="Имя пользователя",
            width=300,
            autofocus=True
        )

        self.email_field = ft.TextField(
            label="Email",
            width=300
        )

        self.password_field = ft.TextField(
            label="Пароль",
            width=300,
            password=True,
            can_reveal_password=True
        )

        self.confirm_password_field = ft.TextField(
            label="Подтверждение пароля",
            width=300,
            password=True,
            can_reveal_password=True
        )

        self.login_btn = ft.ElevatedButton(
            text="Войти",
            width=300,
            on_click=self.login_click
        )

        self.register_btn = ft.ElevatedButton(
            text="Зарегистрироваться",
            width=300,
            on_click=self.register_click
        )

        self.switch_to_register_btn = ft.TextButton(
            text="Нет аккаунта? Зарегистрироваться",
            on_click=self.switch_to_register
        )

        self.switch_to_login_btn = ft.TextButton(
            text="Уже есть аккаунт? Войти",
            on_click=self.switch_to_login
        )

        self.status_text = ft.Text(
            "",
            size=14
        )

        # Форма входа
        self.login_form = ft.Column(
            [
                ft.Text("Вход в систему", size=24, weight=ft.FontWeight.BOLD),
                self.username_field,
                self.password_field,
                self.login_btn,
                self.switch_to_register_btn,
                self.status_text
            ],
            spacing=15,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER
        )

        # Форма регистрации
        self.register_form = ft.Column(
            [
                ft.Text("Регистрация", size=24, weight=ft.FontWeight.BOLD),
                self.username_field,
                self.email_field,
                self.password_field,
                self.confirm_password_field,
                self.register_btn,
                self.switch_to_login_btn,
                self.status_text
            ],
            spacing=15,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER
        )

        # Изначально показываем форму входа
        self.current_form = self.login_form
        page.add(self.login_form)

    def switch_to_register(self, e):
        """Переключение на форму регистрации"""
        self.page.clean()
        self.current_form = self.register_form
        self.status_text.value = ""
        # Очищаем поля
        self.username_field.value = ""
        self.email_field.value = ""
        self.password_field.value = ""
        self.confirm_password_field.value = ""
        self.page.add(self.register_form)
        self.page.update()

    def switch_to_login(self, e):
        """Переключение на форму входа"""
        self.page.clean()
        self.current_form = self.login_form
        self.status_text.value = ""
        # Очищаем поля
        self.username_field.value = ""
        self.password_field.value = ""
        self.page.add(self.login_form)
        self.page.update()

    def validate_register_form(self) -> Tuple[bool, str]:
        if not self.username_field.value:
            return False, "Введите имя пользователя"

        if not self.email_field.value:
            return False, "Введите email"

        if not self.validate_email(self.email_field.value):
            return False, "Введите корректный email"

        if not self.password_field.value:
            return False, "Введите пароль"

        if len(self.password_field.value) < 6:
            return False, "Пароль должен содержать минимум 6 символов"

        if self.password_field.value != self.confirm_password_field.value:
            return False, "Пароли не совпадают"

        return True, ""

    def register_click(self, e):
        """Обработчик регистрации"""
        is_valid, error_msg = self.validate_register_form()

        if not is_valid:
            self.status_text.value = error_msg
            self.status_text.color = "red"
            self.page.update()
            return

        # Показываем индикатор загрузки
        self.register_btn.text = "Регистрация..."
        self.register_btn.disabled = True
        self.page.update()

        # Регистрируем пользователя
        success, message = self.register_user(
            self.username_field.value,
            self.email_field.value,
            self.password_field.value
        )

        if success:
            self.status_text.value = message
            self.status_text.color = "green"
            # Переключаем на форму входа после успешной регистрации
            self.page.clean()
            self.current_form = self.login_form
            self.status_text.value = "Регистрация успешна! Теперь войдите в систему."
            self.status_text.color = "green"
            # Очищаем поля
            self.username_field.value = ""
            self.password_field.value = ""
            self.page.add(self.login_form)
        else:
            self.status_text.value = message
            self.status_text.color = "red"

        # Восстанавливаем кнопку
        self.register_btn.text = "Зарегистрироваться"
        self.register_btn.disabled = False
        self.page.update()

    def login_click(self, e):
        """Обработчик входа"""
        if not self.username_field.value or not self.password_field.value:
            self.status_text.value = "Заполните все поля"
            self.status_text.color = "red"
            self.page.update()
            return

        # Показываем индикатор загрузки
        self.login_btn.text = "Вход..."
        self.login_btn.disabled = True
        self.page.update()

        success, message = self.login_user(
            self.username_field.value,
            self.password_field.value
        )

        if success:
            self.status_text.value = message
            self.status_text.color = "green"
            self.show_main_app()
        else:
            self.status_text.value = message
            self.status_text.color = "red"

        # Восстанавливаем кнопку
        self.login_btn.text = "Войти"
        self.login_btn.disabled = False
        self.page.update()

    def show_main_app(self):
        """Показываем главное приложение после успешного входа"""
        self.page.clean()

        # Панель навигации
        nav_bar = ft.AppBar(
            title=ft.Text(f"Добро пожаловать, {self.current_user['username']}!"),
            bgcolor='blue',
        )

        # Основной контент
        main_content = ft.Column([
            ft.Text("Вы успешно вошли в систему!", size=20, weight=ft.FontWeight.BOLD),
            ft.Text(f"ID пользователя: {self.current_user['user_id']}"),
            ft.Text(f"Email: {self.current_user['email']}"),
            ft.Container(height=20),
            ft.ElevatedButton(
                "Перейти к новостям",
                on_click=self.show_news_app,
                style=ft.ButtonStyle(
                    color='white',
                    bgcolor='green',
                    padding=ft.padding.symmetric(horizontal=20, vertical=12)
                )
            ),
            ft.Container(height=10),
            ft.ElevatedButton(
                "Выйти",
                on_click=self.logout_click,
                style=ft.ButtonStyle(
                    color='white',
                    bgcolor='red',
                    padding=ft.padding.symmetric(horizontal=20, vertical=12)
                )
            )
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER)

        self.page.add(nav_bar, main_content)
        self.page.update()

    def show_news_app(self, e):
        """Переход к основному новостному приложению"""
        try:
            from main import NewsApp
            news_app = NewsApp()
            news_app.current_user = self.current_user
            self.page.clean()
            news_app.main(self.page)
        except ImportError:
            self.status_text.value = "Новостное приложение не найдено"
            self.status_text.color = "red"
            self.page.update()

    def logout_click(self, e):
        """Выход из системы"""
        self.current_user = None
        self.page.clean()
        self.current_form = self.login_form
        self.status_text.value = "Вы вышли из системы"
        self.status_text.color = "blue"
        # Очищаем поля
        self.username_field.value = ""
        self.password_field.value = ""
        self.page.add(self.login_form)
        self.page.update()


if __name__ == "__main__":
    # Запускаем Flet приложение
    app = AuthApp()
    ft.app(target=app.main)