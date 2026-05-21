#!/usr/bin/env python3
"""
Запуск всех B2B сценариев.
Использование:
    python tests/b2b/run_all_scenarios.py                    # Все сценарии
    python tests/b2b/run_all_scenarios.py --type retail_online  # Только один тип
    python tests/b2b/run_all_scenarios.py --limit 3          # Только первые 3
"""
import asyncio
import argparse
import json
import os
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Добавляем корень tg-bot в путь
_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _root not in sys.path:
    sys.path.insert(0, _root)

from telethon import TelegramClient
from telethon.sessions import StringSession
from dotenv import load_dotenv

# Загружаем переменные из tests/.env
_env_path = os.path.join(_root, "tests", ".env")
load_dotenv(_env_path)

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
SESSION_STRING = os.getenv("SESSION_STRING", "")
BOT_USERNAME = os.getenv("BOT_USERNAME", "")


def parse_args():
    parser = argparse.ArgumentParser(description="Запуск B2B сценариев")
    parser.add_argument("--type", "-t", help="Фильтр по типу бизнеса")
    parser.add_argument("--limit", "-l", type=int, help="Максимум сценариев")
    parser.add_argument("--list", action="store_true", help="Показать список сценариев")
    return parser.parse_args()


async def main():
    args = parse_args()
    
    # Импортируем сценарии
    from tests.b2b.all_scenarios import ALL_SCENARIOS, SCENARIOS_BY_TYPE
    from tests.b2b.scenario_runner import (
        ScenarioExecutor, 
        save_result, 
        print_summary,
        ScenarioResult,
    )
    from tests.bot_client import BotTestClient
    
    if args.list:
        print("\n" + "=" * 70)
        print("ДОСТУПНЫЕ СЦЕНАРИИ")
        print("=" * 70)
        for btype, scenarios in SCENARIOS_BY_TYPE.items():
            print(f"\n{btype}:")
            for s in scenarios:
                print(f"  - {s.name}")
        print(f"\nВсего: {len(ALL_SCENARIOS)} сценариев")
        return
    
    # Выбираем сценарии
    if args.type:
        if args.type not in SCENARIOS_BY_TYPE:
            print(f"Неизвестный тип: {args.type}")
            print(f"Доступные типы: {', '.join(SCENARIOS_BY_TYPE.keys())}")
            return
        scenarios = SCENARIOS_BY_TYPE[args.type]
    else:
        scenarios = ALL_SCENARIOS
    
    if args.limit:
        scenarios = scenarios[:args.limit]
    
    print("\n" + "=" * 70)
    print("B2B ТЕСТИРОВАНИЕ")
    print("=" * 70)
    print(f"Сценариев к запуску: {len(scenarios)}")
    print(f"Бот: {BOT_USERNAME}")
    print("=" * 70)
    
    # Проверка конфигурации
    if not all([API_ID, API_HASH, SESSION_STRING, BOT_USERNAME]):
        print("[ERROR] Не настроены переменные окружения!")
        print("Проверьте файл tests/.env:")
        print("  API_ID, API_HASH, SESSION_STRING, BOT_USERNAME")
        return
    
    # Подключаемся к Telegram
    client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
    await client.start()
    
    print(f"Подключено как: {(await client.get_me()).username}")
    
    # Создаём клиент для бота
    bot = BotTestClient(client, BOT_USERNAME)
    executor = ScenarioExecutor(bot)
    
    results: list[ScenarioResult] = []
    
    try:
        for i, scenario in enumerate(scenarios, 1):
            print(f"\n[{i}/{len(scenarios)}] Запуск сценария...")
            
            result = await executor.execute(scenario)
            results.append(result)
            
            # Сохраняем результат
            output_dir = os.path.join(_root, "tests", "b2b", scenario.business_type)
            save_result(result, output_dir)
            
            # Пауза между сценариями (даём боту время обработать)
            if i < len(scenarios):
                print("  Пауза 5 секунд...")
                await asyncio.sleep(5)
    
    except KeyboardInterrupt:
        print("\n[ПРЕРВАНО] Ctrl+C")
    
    finally:
        await client.disconnect()
    
    # Итоговая сводка
    print_summary(results)
    
    # Сохраняем общую сводку
    summary_file = os.path.join(_root, "tests", "b2b", "summary.json")
    summary_data = {
        "timestamp": datetime.now().isoformat(),
        "total": len(results),
        "passed": sum(1 for r in results if r.success),
        "failed": sum(1 for r in results if not r.success),
        "by_type": {},
        "results": [],
    }
    
    for r in results:
        if r.business_type not in summary_data["by_type"]:
            summary_data["by_type"][r.business_type] = {"passed": 0, "failed": 0}
        if r.success:
            summary_data["by_type"][r.business_type]["passed"] += 1
        else:
            summary_data["by_type"][r.business_type]["failed"] += 1
        
        summary_data["results"].append({
            "name": r.scenario_name,
            "type": r.business_type,
            "success": r.success,
            "steps": r.steps_completed,
            "errors": r.errors[:1] if r.errors else [],  # Только первая ошибка
            "duration": r.duration_seconds,
        })
    
    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, ensure_ascii=False, indent=2)
    
    print(f"\nСводка сохранена: {summary_file}")


if __name__ == "__main__":
    asyncio.run(main())
