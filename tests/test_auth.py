"""Вход и выход."""

import re

import pytest

from pages.auth import AuthPage

pytestmark = [pytest.mark.smoke, pytest.mark.auth]


def test_login_wrong_password(page, credentials):
    """Неверный пароль: сайт показывает ошибку и не пускает в кабинет."""
    auth = AuthPage(page)
    auth.login(credentials[0], "definitely-wrong-password")
    auth.error.wait_for()
    assert "/auth/" in page.url, f"При неверном пароле пользователя пустило: {page.url}"


def test_login_success(page, credentials):
    """Верный логин и пароль: открывается личный кабинет."""
    auth = AuthPage(page)
    auth.login_and_wait(*credentials)
    assert "Личный кабинет" in page.title(), f"После входа не открылся личный кабинет: {page.title()}"
    # ссылка «Выйти» подгружается скриптом уже после открытия страницы
    page.locator("a[href*='logout=yes']").first.wait_for(state="attached")


def test_logout(page, credentials):
    """Выход: после него личный кабинет снова закрыт."""
    auth = AuthPage(page)
    auth.login_and_wait(*credentials)
    auth.logout()
    auth.open("/personal/")
    page.wait_for_url(re.compile(r"/auth/"), wait_until="commit")
    assert auth.login_input.is_visible(), "После выхода личный кабинет остался доступен"


def test_personal_requires_login(page):
    """Гостя без входа личный кабинет перенаправляет на форму авторизации."""
    AuthPage(page).open("/personal/")
    page.wait_for_url(re.compile(r"/auth/"), wait_until="commit")
