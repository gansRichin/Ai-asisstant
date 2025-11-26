# dialog_engine.py
import re
import os
from typing import Dict, List, Optional

try:
    from dialog_engine_llm import (
        llm_extract_slots,
        llm_detect_intent,
        CONFIDENCE_THRESHOLD,
        USE_LLM,
    )
except Exception:
    USE_LLM = False
    CONFIDENCE_THRESHOLD = 0.7

ORDER = ["goal", "scope", "rules", "kpi", "artifacts"]

PROMPTS = {
    "ru": {
        "goal": "Звучит интересно. С чего начнем? Какова **главная цель** этой задачи?",
        "scope": "Понял. А **границы проекта (scope)**? Какие системы или отделы затронет?",
        "rules": "Хорошо. Есть ли какие-то важные **бизнес-правила** или ограничения?",
        "kpi": "Отлично. А как мы поймем, что успех достигнут? Какие **KPI** или метрики важны?",
        "artifacts": "Почти готово. Какие **артефакты** нужны в итоге? Use Case, BPMN, User Stories?",
    },
    "kz": {
        "goal": "Қызықты. Неге бастаймыз? Осы тапсырманың **басты мақсаты** неде?",
        "scope": "Түсінікті. Ал **жобаның ауқымы (scope)** қандай? Қандай жүйелер немесе бөлімдерді қамтиды?",
        "rules": "Жақсы. Маңызды **бизнес ережелер** немесе шектеулер бар ма?",
        "kpi": "Керемет. Сәттілікке қалай жеткенімізді білеміз? Қандай **KPI** немесе метрикалар маңызды?",
        "artifacts": "Аз қалды. Соңында қандай **артефактілер** керек? Use Case, BPMN, User Stories?",
    },
}


def missing_slots(slots: Dict[str, Optional[str]]) -> List[str]:
    return [k for k, v in slots.items() if not v]


def is_affirmative(text: str) -> bool:
    return bool(re.search(r"\b(да|давай|ок|окей|конечно|ага|ладно|иә|жарайды|әрине)\b", text.lower()))


def is_negative(text: str) -> bool:
    return bool(re.search(r"\b(нет|не|не надо|не хочу|отмена|жоқ)\b", text.lower()))


def detect_language_local(text: str) -> str:
    """Простое определение языка по ключевым словам."""
    t = text.lower()
    if any(word in t for word in
           ["сәлем", "мақсат", "ауқым", "иә", "жарайды", "жоқ", "керемет", "жүйелер", "бөлімдер"]):
        return "kz"
    return "ru"


def handle_user_input(
        text: str,
        slots: Dict[str, Optional[str]],
        last_prompt: Optional[str] = None,
) -> Dict[str, object]:
    updated = dict(slots)
    text_lower = text.lower()
    debug_info = {}

    # Определяем язык локально, это надежнее
    current_lang = detect_language_local(text)

    # --- ШАГ 1: Проверяем ответ на финальный вопрос (самый высокий приоритет) ---
    is_final_question_prompt = (
            last_prompt and
            (
                    "сгенерировать?" in last_prompt.lower() or
                    "құрастыру керек пе?" in last_prompt.lower() or
                    "готов сформировать" in last_prompt.lower()
            )
    )

    if is_final_question_prompt:
        if is_affirmative(text):
            reply = "Әрі қарай, құжаттарды құрастырамын..." if current_lang == "kz" else "Отлично! Формирую BRD и артефакты прямо сейчас..."
            return {"reply": reply, "intent": "confirm_generate", "updated_slots": updated, "generate_now": True,
                    "lang": current_lang, "debug": debug_info}
        if is_negative(text):
            reply = "Түсіндім. Онда егжей-тегжейлі айтайық. Осы тапсырма үшін тағы не маңызды?" if current_lang == "kz" else "Понял. Давайте тогда уточним детали. Что еще важно для этой задачи?"
            return {"reply": reply, "intent": "decline_generate", "updated_slots": updated, "generate_now": False,
                    "lang": current_lang, "debug": debug_info}

    # --- ШАГ 2: Проверяем простые намерения локально (средний приоритет) ---
    if re.search(r"\b(привет|здравствуй|сәлем|hi|hello)\b", text_lower):
        reply = "Сәлем! Мен бизнес-анализ бойынша AI-көмекшіміз. Қандай тапсырманы шешеміз?" if current_lang == "kz" else "Здравствуйте! Я ваш AI-помощник по бизнес-анализу. Расскажите, какую задачу мы будем решать?"
        return {"reply": reply, "intent": "greeting", "updated_slots": updated, "generate_now": False,
                "lang": current_lang, "debug": debug_info}

    if re.search(r"\b(что ты умеешь|помощь|help|нұсқау|инструкция)\b", text_lower):
        reply = ("Мен талаптарды жинап, олардан құжат (BRD) жасауға көмектесемін. "
                 "Тапсырманы өз сөзіңізбен сипаттаңыз, мысалы: "
                 "'транзакциялар бойынша есепті автоматтандыруды қалаймын'.") if current_lang == "kz" else \
            ("Я помогаю собрать требования и сформировать из них документ (BRD). "
             "Просто опишите вашу задачу своими словами, например: "
             "'хочу автоматизировать отчетность по транзакциям'.")
        return {"reply": reply, "intent": "help", "updated_slots": updated, "generate_now": False, "lang": current_lang,
                "debug": debug_info}

    # --- ШАГ 3: Если локально не определили, используем LLM (низкий приоритет) ---
    # По умолчанию считаем, что это предоставление требований
    intent = "provide_requirements"
    if USE_LLM:
        try:
            # Вызываем LLM только для извлечения слотов, намерение мы уже определили
            llm_result = llm_extract_slots(text, slots)
            debug_info = llm_result.get("debug", {})
            new_slots = llm_result.get("slots", {})
            for k, v in new_slots.items():
                if v and not updated.get(k):
                    updated[k] = v
        except Exception as e:
            print(f"LLM extraction failed: {e}")
            debug_info = {"error": str(e), "fallback_to_local": True}
    else:
        # Mock-логика
        if "цель" in text_lower or "мақсат" in text_lower: updated["goal"] = text
        if "scope" in text_lower or "ауқым" in text_lower or "шегінде" in text_lower: updated["scope"] = text
        if "ереже" in text_lower or "правил" in text_lower: updated["rules"] = text
        debug_info = {"mock_mode": True}

    # --- ШАГ 4: Основная логика: собираем информацию и задаем вопросы ---
    need = missing_slots(updated)
    if not need:
        final_msg = "Әрі қарай, менде барлық ақпарат бар! BRD және артефактілерді құрастыру керек пе?" if current_lang == "kz" else "Отлично, у меня есть вся информация! Готов сформировать BRD и артефакты. Сгенерировать?"
        return {"reply": final_msg, "intent": "complete", "updated_slots": updated, "generate_now": False,
                "lang": current_lang, "debug": debug_info}

    next_slot = need[0]
    reply = PROMPTS[current_lang][next_slot]
    return {"reply": reply, "intent": "provide_requirements", "updated_slots": updated, "generate_now": False,
            "lang": current_lang, "debug": debug_info}