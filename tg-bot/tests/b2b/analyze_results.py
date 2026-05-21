#!/usr/bin/env python3
"""
Анализ результатов B2B тестирования.
Читает результаты из JSON файлов и формирует отчёт с рекомендациями.
"""
import json
import os
import sys
from collections import defaultdict
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Корень проекта
_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_all_results():
    """Загрузить все результаты из папок tests/b2b/*."""
    results = []
    b2b_dir = os.path.join(_root, "tests", "b2b")
    
    for folder in os.listdir(b2b_dir):
        folder_path = os.path.join(b2b_dir, folder)
        if not os.path.isdir(folder_path):
            continue
        
        for filename in os.listdir(folder_path):
            if not filename.endswith(".json"):
                continue
            
            filepath = os.path.join(folder_path, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    data["_folder"] = folder
                    data["_file"] = filename
                    results.append(data)
            except Exception as e:
                print(f"[WARN] Не удалось прочитать {filepath}: {e}")
    
    return results


def analyze_technical_issues(results: list) -> list[dict]:
    """Анализ технических проблем."""
    issues = []
    
    # 1. Ошибки выполнения
    for r in results:
        if not r.get("success", True):
            for error in r.get("errors", []):
                issues.append({
                    "type": "execution_error",
                    "severity": "high",
                    "scenario": r.get("scenario_name"),
                    "business_type": r.get("business_type"),
                    "description": f"Ошибка выполнения: {error[:200]}",
                })
    
    # 2. Таймауты
    timeout_count = sum(1 for r in results for e in r.get("errors", []) if "Timeout" in e)
    if timeout_count > 0:
        issues.append({
            "type": "timeout",
            "severity": "high",
            "description": f"Таймауты в {timeout_count} сценариях. Возможно бот отвечает слишком медленно или зависает.",
            "recommendation": "Увеличить timeout в настройках или оптимизировать обработку на стороне бота.",
        })
    
    # 3. Проблемы с кнопками
    button_errors = [r for r in results for e in r.get("errors", []) if "Button" in e and "not found" in e]
    if button_errors:
        issues.append({
            "type": "button_mismatch",
            "severity": "medium",
            "description": f"В {len(button_errors)} сценариях не найдены ожидаемые кнопки.",
            "recommendation": "Проверить соответствие текстов кнопок в тестах и в боте.",
        })
    
    # 4. Медленные сценарии
    slow_scenarios = [r for r in results if r.get("duration_seconds", 0) > 120]
    if slow_scenarios:
        issues.append({
            "type": "slow_execution",
            "severity": "low",
            "description": f"{len(slow_scenarios)} сценариев выполняются дольше 2 минут.",
            "recommendation": "Оптимизировать обработку на стороне бота или уменьшить задержки в тестах.",
        })
    
    # 5. Незавершённые сценарии
    incomplete = [r for r in results if r.get("steps_completed", 0) < r.get("total_steps", 33)]
    if incomplete:
        avg_steps = sum(r.get("steps_completed", 0) for r in incomplete) / len(incomplete)
        issues.append({
            "type": "incomplete_scenarios",
            "severity": "high",
            "description": f"{len(incomplete)} сценариев не завершены полностью. Среднее количество шагов: {avg_steps:.0f}",
            "recommendation": "Проверить логику бота на шагах где происходит сбой.",
        })
    
    return issues


def analyze_ux_issues(results: list) -> list[dict]:
    """Анализ UX проблем на основе диалогов."""
    issues = []
    all_dialogs = []
    
    for r in results:
        dialog = r.get("dialog", [])
        all_dialogs.extend(dialog)
    
    if not all_dialogs:
        return issues
    
    # 1. Анализ вопросов без кнопок
    no_button_questions = [d for d in all_dialogs if not d.get("buttons")]
    text_only_count = len(no_button_questions)
    
    if text_only_count > len(all_dialogs) * 0.5:
        issues.append({
            "type": "ux_missing_buttons",
            "severity": "medium",
            "description": f"Более 50% вопросов ({text_only_count}) не имеют кнопок быстрого ответа.",
            "recommendation": "Добавить кнопки с вариантами ответов где это уместно для ускорения прохождения.",
        })
    
    # 2. Длинные тексты вопросов
    long_questions = [d for d in all_dialogs if len(d.get("question", "")) > 500]
    if long_questions:
        issues.append({
            "type": "ux_long_questions",
            "severity": "low",
            "description": f"{len(long_questions)} вопросов имеют текст длиннее 500 символов.",
            "recommendation": "Сократить тексты вопросов для лучшей читаемости на мобильных.",
        })
    
    # 3. Однотипные ответы "Пропустить"
    skip_count = sum(1 for d in all_dialogs if "Пропустить" in str(d.get("answer", "")))
    total_steps = len(all_dialogs)
    if total_steps > 0 and skip_count / total_steps > 0.3:
        issues.append({
            "type": "ux_too_many_skips",
            "severity": "medium",
            "description": f"Более 30% ответов ({skip_count}/{total_steps}) - 'Пропустить'.",
            "recommendation": "Пересмотреть обязательность полей или улучшить формулировки вопросов.",
        })
    
    return issues


def analyze_product_issues(results: list) -> list[dict]:
    """Анализ продуктовых проблем."""
    issues = []
    
    # 1. Группировка по типам бизнеса
    by_type = defaultdict(list)
    for r in results:
        by_type[r.get("business_type", "unknown")].append(r)
    
    # 2. Проверка покрытия типов бизнеса
    expected_types = 14  # По ТЗ
    actual_types = len(by_type)
    if actual_types < expected_types:
        issues.append({
            "type": "coverage_missing_types",
            "severity": "medium",
            "description": f"Протестировано {actual_types} из {expected_types} типов бизнеса.",
            "recommendation": f"Добавить тесты для недостающих типов.",
        })
    
    # 3. Проверка количества сценариев на тип
    for btype, type_results in by_type.items():
        if len(type_results) < 3:
            issues.append({
                "type": "coverage_few_scenarios",
                "severity": "low",
                "description": f"Тип '{btype}' имеет только {len(type_results)} сценариев (ожидается 3).",
                "recommendation": f"Добавить сценарии для типа '{btype}'.",
            })
    
    # 4. Анализ использования карточек товаров
    card_scenarios = [r for r in results for d in r.get("dialog", []) if "offer_card" in d.get("field_name", "")]
    if len(card_scenarios) < len(results) * 0.3:
        issues.append({
            "type": "feature_underused_cards",
            "severity": "medium",
            "description": "Менее 30% сценариев используют карточки товаров/услуг.",
            "recommendation": "Увеличить покрытие функционала карточек товаров.",
        })
    
    # 5. Анализ использования FAQ
    faq_scenarios = [r for r in results for d in r.get("dialog", []) if "faq" in d.get("field_name", "").lower()]
    if len(faq_scenarios) < len(results) * 0.2:
        issues.append({
            "type": "feature_underused_faq",
            "severity": "low",
            "description": "Менее 20% сценариев используют FAQ.",
            "recommendation": "Добавить тестирование FAQ для большего количества сценариев.",
        })
    
    return issues


def generate_recommendations(technical: list, ux: list, product: list) -> list[str]:
    """Генерация приоритезированного списка рекомендаций."""
    recommendations = []
    
    # Сортируем по severity
    severity_order = {"high": 0, "medium": 1, "low": 2}
    all_issues = sorted(
        technical + ux + product,
        key=lambda x: severity_order.get(x.get("severity", "low"), 3)
    )
    
    seen = set()
    for issue in all_issues:
        rec = issue.get("recommendation")
        if rec and rec not in seen:
            severity = issue.get("severity", "low")
            prefix = {"high": "[ВАЖНО]", "medium": "[СРЕДНЕ]", "low": "[НИЗКО]"}.get(severity, "")
            recommendations.append(f"{prefix} {rec}")
            seen.add(rec)
    
    return recommendations


def print_report(results: list):
    """Вывести полный отчёт."""
    print("\n" + "=" * 80)
    print("АНАЛИЗ РЕЗУЛЬТАТОВ B2B ТЕСТИРОВАНИЯ")
    print("=" * 80)
    
    # Общая статистика
    total = len(results)
    passed = sum(1 for r in results if r.get("success", False))
    failed = total - passed
    avg_duration = sum(r.get("duration_seconds", 0) for r in results) / total if total > 0 else 0
    
    print(f"\n📊 ОБЩАЯ СТАТИСТИКА:")
    print(f"  • Всего сценариев: {total}")
    print(f"  • Успешно: {passed} ({passed/total*100:.0f}%)" if total > 0 else "")
    print(f"  • Ошибок: {failed}")
    print(f"  • Средняя длительность: {avg_duration:.1f} сек")
    
    # По типам бизнеса
    by_type = defaultdict(lambda: {"passed": 0, "failed": 0})
    for r in results:
        key = r.get("business_type", "unknown")
        if r.get("success", False):
            by_type[key]["passed"] += 1
        else:
            by_type[key]["failed"] += 1
    
    print(f"\n📁 ПО ТИПАМ БИЗНЕСА:")
    for btype, stats in sorted(by_type.items()):
        total_type = stats["passed"] + stats["failed"]
        status = "✓" if stats["failed"] == 0 else "✗"
        print(f"  {status} {btype}: {stats['passed']}/{total_type}")
    
    # Анализ проблем
    print(f"\n🔧 ТЕХНИЧЕСКИЕ ПРОБЛЕМЫ:")
    technical = analyze_technical_issues(results)
    if technical:
        for issue in technical:
            sev = {"high": "❗", "medium": "⚠️", "low": "ℹ️"}.get(issue.get("severity"), "")
            print(f"  {sev} {issue.get('description', '')}")
    else:
        print("  ✓ Критических технических проблем не обнаружено")
    
    print(f"\n🎨 UX ПРОБЛЕМЫ:")
    ux = analyze_ux_issues(results)
    if ux:
        for issue in ux:
            sev = {"high": "❗", "medium": "⚠️", "low": "ℹ️"}.get(issue.get("severity"), "")
            print(f"  {sev} {issue.get('description', '')}")
    else:
        print("  ✓ UX проблем не обнаружено")
    
    print(f"\n📦 ПРОДУКТОВЫЕ ПРОБЛЕМЫ:")
    product = analyze_product_issues(results)
    if product:
        for issue in product:
            sev = {"high": "❗", "medium": "⚠️", "low": "ℹ️"}.get(issue.get("severity"), "")
            print(f"  {sev} {issue.get('description', '')}")
    else:
        print("  ✓ Продуктовых проблем не обнаружено")
    
    # Рекомендации
    print(f"\n💡 РЕКОМЕНДАЦИИ:")
    recommendations = generate_recommendations(technical, ux, product)
    if recommendations:
        for i, rec in enumerate(recommendations, 1):
            print(f"  {i}. {rec}")
    else:
        print("  ✓ Все тесты прошли успешно, рекомендаций нет")
    
    print("\n" + "=" * 80)


def main():
    results = load_all_results()
    
    if not results:
        print("[WARN] Результаты не найдены. Сначала запустите тесты:")
        print("  python tests/b2b/run_all_scenarios.py")
        return
    
    print_report(results)
    
    # Сохраняем отчёт
    report_file = os.path.join(_root, "tests", "b2b", "analysis_report.json")
    
    technical = analyze_technical_issues(results)
    ux = analyze_ux_issues(results)
    product = analyze_product_issues(results)
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "total_scenarios": len(results),
        "passed": sum(1 for r in results if r.get("success", False)),
        "failed": sum(1 for r in results if not r.get("success", True)),
        "technical_issues": technical,
        "ux_issues": ux,
        "product_issues": product,
        "recommendations": generate_recommendations(technical, ux, product),
    }
    
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"Отчёт сохранён: {report_file}")


if __name__ == "__main__":
    main()
