# Автотесты входа QualityShop

Учебный проект для портфолио тестировщика ПО.

## Что тестируется
Функция входа на публичном учебном сайте QualityShop.SUT.

## Сценарии
1. Позитивный вход (admin@test.com / admin123)
2. Неверный пароль
3. Пустые поля
4. Некорректный формат email
5. Заблокированный пользователь

## Технологии
- Python 3.14
- Playwright
- pytest

## Как запустить

pip install -r requirements.txt
python -m playwright install
python -m pytest test_login.py -s -v