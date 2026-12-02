import re

from .base import BasePage


class AuthPage(BasePage):
    URL = "/auth/"

    @property
    def login_input(self):
        return self.page.locator("#USER_LOGIN_POPUP")

    @property
    def password_input(self):
        return self.page.locator("#USER_PASSWORD_POPUP")

    @property
    def submit(self):
        return self.page.locator("button[name=Login1]")

    @property
    def error(self):
        return self.page.get_by_text("Неверный логин или пароль")

    def login(self, login: str, password: str):
        self.open(self.URL)
        self.login_input.fill(login)
        self.password_input.fill(password)
        self.submit.click()

    def login_and_wait(self, login: str, password: str):
        self.login(login, password)
        self.page.wait_for_url(re.compile(r"/personal/"), wait_until="commit")

    def logout(self):
        # ссылка выхода спрятана в выпадающем меню — переходим по её адресу
        href = self.page.locator("a[href*='logout=yes']").first.get_attribute("href")
        self.open(href)
