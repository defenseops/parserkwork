import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "600"))


async def run_scheduler(send_order_fn):
    from parser import check_new_orders

    print(f"Планировщик запущен. Проверка каждые {CHECK_INTERVAL} секунд.")

    while True:
        try:
            print("Проверяю новые заказы...")
            orders = await check_new_orders()
            if orders:
                print(f"Найдено {len(orders)} новых заказов.")
                for order in orders:
                    await send_order_fn(order)
            else:
                print("Новых подходящих заказов нет.")
        except Exception as e:
            print(f"Ошибка при проверке заказов: {e}")

        await asyncio.sleep(CHECK_INTERVAL)
