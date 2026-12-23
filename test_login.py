"""
Автотесты функции входа на QualityShop (Enterprise E-Commerce SUT).
Запуск всех сценариев:      pytest test_login.py -s
Запуск одного сценария:     pytest test_login.py -s -k test_positive_login
"""

import functools
import os
import re

import pytest
from playwright.sync_api import (
    Error as PlaywrightError,
    TimeoutError as PlaywrightTimeoutError,
    expect,
    sync_playwright,
)

# ======================= НАСТРОЙКИ =======================
BASE_URL = os.getenv("BASE_URL", "https://r-ankur2k.github.io/QualityShop.SUT")
LOGIN_URL = f"{BASE_URL}/login.html"

# Валидные тестовые данные (согласно документации сайта)
VALID_EMAIL = "admin@test.com"
VALID_PASSWORD = "admin123" 

# Заблокированного аккаунта на сайте нет — сценарий будет пропущен
LOCKED_EMAIL = os.getenv("LOCKED_EMAIL", "locked_user@test.com")
LOCKED_PASSWORD = os.getenv("LOCKED_PASSWORD", "locked123")

EXPECT_TIMEOUT = 7000
expect.set_options(timeout=EXPECT_TIMEOUT)


# ======================= ФИКСТУРЫ =======================
@pytest.fixture
def page():
    """Запускает браузер с видимым окном и отдаёт чистую страницу для каждого теста."""
    with sync_playwright() as p:
        # headless=False — окно браузера видно; slow_mo замедляет действия, чтобы удобно наблюдать
        browser = p.chromium.launch(headless=False, slow_mo=300)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        yield page
        context.close()
        browser.close()


# ======================= ДЕКОРАТОР ВЫВОДА =======================
def scenario(title: str):
    """Оборачивает сценарий: ловит ошибки и печатает ✅ / ❌ с понятной причиной."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                func(*args, **kwargs)
                print(f"\n✅ Сценарий {title} пройден")
            except pytest.skip.Exception as e:
                print(f"\n⏭️ Сценарий {title} пропущен: {e}")
                raise
            except AssertionError as e:
                # Сюда попадают провалы expect() и assert
                reason = str(e).strip().splitlines()[0] if str(e).strip() else "проверка не выполнена"
                print(f"\n❌ Сценарий {title} провален: {reason}")
                raise
            except PlaywrightTimeoutError as e:
                print(f"\n❌ Сценарий {title} провален: не дождались элемента/действия ({e.message.splitlines()[0]})")
                raise
            except PlaywrightError as e:
                print(f"\n❌ Сценарий {title} провален: ошибка Playwright ({str(e).splitlines()[0]})")
                raise
            except Exception as e:
                print(f"\n❌ Сценарий {title} провален: непредвиденная ошибка — {e}")
                raise
        return wrapper
    return decorator


# ======================= ХЕЛПЕРЫ (локаторы и действия) =======================
def email_input(page):
    # Сначала пробуем data-test-id, затем стандартные варианты
    return page.locator(
        '[data-test-id="login-email"], [data-test-id="email-input"], '
        'input[type="email"], input[name="email"]'
    ).first


def password_input(page):
    return page.locator(
        '[data-test-id="login-password"], [data-test-id="password-input"], '
        'input[type="password"]'
    ).first


def submit_button(page):
    return page.locator(
        '[data-test-id="login-submit"], [data-test-id="login-button"], button[type="submit"]'
    ).first


def error_message(page, pattern: str):
    """Ищет видимое сообщение (на русском или английском) по регулярному выражению."""
    return page.get_by_text(re.compile(pattern, re.I)).first


def open_login_page(page):
    """Открывает страницу входа и убеждается, что форма загрузилась."""
    page.goto(LOGIN_URL, wait_until="domcontentloaded")
    expect(email_input(page)).to_be_visible()
    expect(password_input(page)).to_be_visible()


def fill_and_submit(page, email: str, password: str):
    """Заполняет форму (если значения не пустые) и нажимает кнопку входа."""
    if email:
        email_input(page).fill(email)
    if password:
        password_input(page).fill(password)
    submit_button(page).click()


def assert_validation(page, field, custom_pattern: str, what: str):
    """
    Проверяет ошибку валидации. Подходят оба варианта:
    1) кастомное сообщение на странице;
    2) встроенная HTML5-валидация браузера (validationMessage).
    """
    try:
        expect(error_message(page, custom_pattern)).to_be_visible(timeout=2500)
        return
    except AssertionError:
        pass  # кастомного сообщения нет — проверим нативную валидацию

    native_msg = field.evaluate("el => el.validationMessage")
    assert native_msg, f"Не появилось сообщение о валидации: {what}"
    print(f"ℹ️ Сработала встроенная валидация браузера: «{native_msg}»")


# ======================= СЦЕНАРИИ =======================
@scenario("1 (позитивный вход)")
def test_positive_login(page):
    open_login_page(page)
    fill_and_submit(page, VALID_EMAIL, VALID_PASSWORD)

    # Проверяем, что перешли на страницу администратора
    expect(page).to_have_url(re.compile(r"admin\.html|index\.html|products\.html", re.I))

    # Проверяем, что в шапке есть кнопка выхода
    logout = page.locator('[data-test-id="logout-button"], [data-test-id="logout"]').or_(
        page.get_by_role("button", name=re.compile(r"logout|sign out|выйти", re.I))
    ).or_(
        page.get_by_role("link", name=re.compile(r"logout|sign out|выйти", re.I))
    ).first
    expect(logout).to_be_visible()


@scenario("2 (неверный пароль)")
def test_negative_wrong_password(page):
    # 1. Открываем страницу входа
    open_login_page(page)
    url_before = page.url  # запоминаем URL, чтобы сравнить после попытки входа

    # 2–3. Валидный email + неверный пароль, нажимаем «Войти»
    fill_and_submit(page, VALID_EMAIL, "wrongpass123")

    # 4. Пользователь должен остаться на странице входа
    expect(page).to_have_url(url_before)
    assert "login.html" in page.url, f"Ожидали остаться на странице входа, но URL: {page.url}"


@scenario("3 (пустые поля)")
def test_negative_empty_fields(page):
    # 1. Открываем страницу входа
    open_login_page(page)
    url_before = page.url

    # 2–3. Ничего не вводим и нажимаем кнопку входа
    submit_button(page).click()

    # 4. Ожидаем сообщение «Введите email» / «Email is required» или нативную подсказку браузера
    assert_validation(
        page,
        email_input(page),
        r"enter.*email|email.*required|required|введите email|обязательн",
        "пустое поле email",
    )

    # Вход не должен состояться
    expect(page).to_have_url(url_before)


@scenario("4 (некорректный формат email)")
def test_negative_invalid_email_format(page):
    # 1. Открываем страницу входа
    open_login_page(page)
    url_before = page.url

    # 2–3. Вводим «not-an-email» и любой пароль, жмём кнопку входа
    fill_and_submit(page, "not-an-email", "somepassword")

    # 4. Проверяем сообщение о неверном формате email (кастомное или браузерное)
    assert_validation(
        page,
        email_input(page),
        r"valid email|invalid email|email format|@|некорректн|неверный формат",
        "неверный формат email",
    )
    expect(page).to_have_url(url_before)


@scenario("5 (заблокированный пользователь)")
def test_negative_locked_user(page):
    # 1. Открываем страницу входа
    open_login_page(page)

    # 2–3. Вводим данные заблокированного пользователя и жмём кнопку входа
    fill_and_submit(page, LOCKED_EMAIL, LOCKED_PASSWORD)

    # 4. Ищем сообщение о блокировке
    locked_pattern = r"locked|blocked|suspended|disabled|заблокирован"
    try:
        expect(error_message(page, locked_pattern)).to_be_visible(timeout=4000)
    except AssertionError:
        # Если на сайте нет такого аккаунта, придёт обычная «неверные данные» — это не баг
        generic = error_message(page, r"invalid|incorrect|wrong|неверн")
        if generic.is_visible():
            pytest.skip(
                "На сайте нет заблокированного аккаунта (получена общая ошибка входа). "
                "Задай LOCKED_EMAIL / LOCKED_PASSWORD, если такой аккаунт существует."
            )
        raise AssertionError("Не появилось сообщение о блокировке аккаунта")


# ======================= ЗАПУСК НАПРЯМУЮ =======================
if __name__ == "__main__":
    # Позволяет запустить файл командой: python test_login.py
    raise SystemExit(pytest.main([__file__, "-s", "-v"]))
