import os
import re
from playwright.async_api import async_playwright, Page, BrowserContext
from dotenv import load_dotenv
from storage import is_seen, mark_seen

load_dotenv()

KWORK_LOGIN = os.getenv("KWORK_LOGIN")
KWORK_PASSWORD = os.getenv("KWORK_PASSWORD")
KEYWORDS = [k.strip().lower() for k in os.getenv("KEYWORDS", "").split(",") if k.strip()]
EXCLUDE_KEYWORDS = [k.strip().lower() for k in os.getenv("EXCLUDE_KEYWORDS", "").split(",") if k.strip()]
MIN_BUDGET = int(os.getenv("MIN_BUDGET", "0"))
PAGES_TO_PARSE = int(os.getenv("PAGES_TO_PARSE", "3"))

SESSION_FILE = "session.json"
PROJECTS_URL = "https://kwork.ru/projects?c=11"


async def do_login(page: Page, context: BrowserContext):
    """Логинится на Kwork и сохраняет сессию."""
    print("Выполняю авторизацию на Kwork...")
    await page.goto("https://kwork.ru/login")
    await page.wait_for_selector('input[placeholder="Электронная почта или логин"]', timeout=20000)
    await page.fill('input[placeholder="Электронная почта или логин"]', KWORK_LOGIN)
    await page.fill('input[placeholder="Пароль"]', KWORK_PASSWORD)
    await page.click('button.auth-form__button')
    await page.wait_for_timeout(5000)

    if "/login" in page.url:
        raise Exception("Ошибка авторизации — проверь логин и пароль в .env")

    await context.storage_state(path=SESSION_FILE)
    print("Авторизация успешна, сессия сохранена.")


async def open_projects_page(page: Page, context: BrowserContext):
    """Открывает страницу заказов, при необходимости перелогинивается."""
    await page.goto(PROJECTS_URL)
    await page.wait_for_timeout(3000)

    # Если редирект на логин — авторизуемся и повторяем
    if "/login" in page.url:
        if os.path.exists(SESSION_FILE):
            os.remove(SESSION_FILE)
        await do_login(page, context)
        await page.goto(PROJECTS_URL)
        await page.wait_for_timeout(3000)

    # Финальная проверка
    if "/login" in page.url:
        raise Exception("Не удалось открыть страницу заказов после авторизации")


def parse_budget(text: str) -> int:
    digits = re.sub(r"[^\d]", "", text)
    return int(digits) if digits else 0


def matches_filters(title: str, description: str) -> bool:
    text = (title + " " + description).lower()
    for word in EXCLUDE_KEYWORDS:
        if word in text:
            return False
    return any(word in text for word in KEYWORDS)


async def parse_cards(page: Page) -> list[dict]:
    cards = await page.query_selector_all(".want-card")
    orders = []

    for card in cards:
        try:
            link_el = await card.query_selector("a[href*='/projects/']")
            if not link_el:
                continue

            href = await link_el.get_attribute("href")
            if not href:
                continue

            order_id = href.strip("/").split("/")[-1]
            if is_seen(order_id):
                continue

            title_el = await card.query_selector(".wants-card__header-title")
            title = (await title_el.inner_text()).strip() if title_el else (await link_el.inner_text()).strip()

            desc_el = await card.query_selector(".wants-card__description-text")
            description = (await desc_el.inner_text()).strip() if desc_el else ""

            budget_el = await card.query_selector(".wants-card__price")
            budget_text = (await budget_el.inner_text()).strip() if budget_el else ""
            budget = parse_budget(budget_text)

            full_url = f"https://kwork.ru{href}" if href.startswith("/") else href

            if matches_filters(title, description):
                orders.append({
                    "id": order_id,
                    "title": title,
                    "description": description,
                    "budget": budget,
                    "budget_text": budget_text,
                    "url": full_url,
                })

        except Exception:
            continue

    return orders


async def fetch_orders(page: Page, context: BrowserContext) -> list[dict]:
    all_orders = []

    for pg in range(1, PAGES_TO_PARSE + 1):
        url = f"{PROJECTS_URL}&page={pg}"
        await page.goto(url)

        if "/login" in page.url:
            if os.path.exists(SESSION_FILE):
                os.remove(SESSION_FILE)
            await do_login(page, context)
            await page.goto(url)

        try:
            await page.wait_for_selector(".want-card", timeout=15000)
        except Exception:
            print(f"Страница {pg}: карточки не найдены, пропускаю.")
            break

        orders = await parse_cards(page)
        all_orders.extend(orders)
        print(f"Страница {pg}: найдено {len(orders)} новых подходящих заказов.")

    return all_orders


async def check_new_orders() -> list[dict]:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)

        if os.path.exists(SESSION_FILE):
            context = await browser.new_context(storage_state=SESSION_FILE)
        else:
            context = await browser.new_context()
            page = await context.new_page()
            await do_login(page, context)
            await page.close()

        page = await context.new_page()
        orders = await fetch_orders(page, context)

        for order in orders:
            mark_seen(order["id"])

        await context.storage_state(path=SESSION_FILE)
        await browser.close()

        return orders


async def send_response(order_url: str, response_text: str) -> bool:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)

        if os.path.exists(SESSION_FILE):
            context = await browser.new_context(storage_state=SESSION_FILE)
        else:
            context = await browser.new_context()

        page = await context.new_page()
        await page.goto(order_url)
        await page.wait_for_timeout(3000)

        if "/login" in page.url:
            if os.path.exists(SESSION_FILE):
                os.remove(SESSION_FILE)
            await do_login(page, context)
            await page.goto(order_url)
            await page.wait_for_timeout(3000)

        respond_btn = await page.query_selector("button.want-respond, a.want-respond, button[data-name='respond']")
        if respond_btn:
            await respond_btn.click()
            await page.wait_for_timeout(2000)

        textarea = await page.query_selector("textarea[name='description'], textarea.kwork-textarea, .respond-form textarea")
        if textarea:
            await textarea.fill(response_text)
            await page.wait_for_timeout(500)

            submit_btn = await page.query_selector("button[type='submit'].respond-btn, .respond-form button[type='submit']")
            if submit_btn:
                await submit_btn.click()
                await page.wait_for_timeout(3000)
                await context.storage_state(path=SESSION_FILE)
                await browser.close()
                return True

        await browser.close()
        return False
