import asyncio
from bot import start_bot, send_order
from scheduler import run_scheduler


async def main():
    await asyncio.gather(
        start_bot(),
        run_scheduler(send_order),
    )


if __name__ == "__main__":
    print("Запуск бота...")
    asyncio.run(main())
