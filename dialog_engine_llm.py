# dialog_engine_llm.py
import os
import json
import time
import re
from typing import Dict, Optional, Tuple

# --- Переменные для переключения "мозгов" ---
USE_MOCK = os.getenv("USE_MOCK_LLM") == "1"
USE_LLM = not USE_MOCK

# --- Общие параметры ---
MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "600"))
TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.0"))
RETRIES = int(os.getenv("LLM_RETRIES", "3"))
RETRY_BACKOFF = float(os.getenv("LLM_RETRY_BACKOFF", "1.0"))
CONFIDENCE_THRESHOLD = float(os.getenv("LLM_CONF_THRESHOLD", "0.7"))

# ---------------------------
# MOCK IMPLEMENTATION
# ---------------------------
if USE_MOCK:
    def llm_detect_intent(text: str) -> Tuple[str, float, str]:
        t = (text or "").lower()
        lang = "kz" if any(word in t for word in ["сәлем", "мақсат", "ауқым", "иә", "жоқ"]) else "ru"
        if any(w in t for w in ("привет", "здравствуй", "hello", "hi", "сәлем")):
            return "greeting", 0.95, lang
        if any(w in t in ("kpi", "kpi:", "метрик", "показател", "цель", "scope", "область", "транзакц", "мақсат",
                          "ауқым", "ереже")):
            return "provide_requirements", 0.9, lang
        if any(w in t for w in ("что ты умеешь", "помощь", "help", "нұсқау", "инструкция")):
            return "help", 0.8, lang
        return "free_form", 0.6, lang


    def llm_extract_slots(text: str, existing: Dict[str, Optional[str]], lang: str = "ru") -> Dict[str, any]:
        slots = dict(existing or {})
        t = (text or "").lower()
        if "транзак" in t or "отчет" in t or "отчёт" in t:
            slots.setdefault("goal", "Автоматизация отчётности по транзакциям")
        if "мобильн" in t or "мобил" in t or "mobile" in t:
            slots.setdefault("scope", "Мобильный банк")
        if "kpi" in t or "время" in t or "точност" in t:
            slots.setdefault("kpi", "Время обработки; Точность показателей")
        if "use case" in t or "user stories" in t or "user story" in t:
            slots.setdefault("artifacts", "Use Case; User Stories")

        next_question = None
        need = [k for k, v in slots.items() if not v]
        if need:
            prompts = {"goal": "Опишите цель...", "scope": "Укажите scope...", "rules": "Есть ли правила?",
                       "kpi": "Какие KPI?", "artifacts": "Какие артефакты?"}
            next_question = prompts[need[0]]

        confidence = 0.85
        intent = "provide_requirements"
        return {"slots": slots, "next_question": next_question, "confidence": confidence, "intent": intent,
                "debug": {"mock_mode": True}}


    def llm_generate_brd(slots: Dict[str, Optional[str]], lang: str = "ru") -> str:
        ts = time.strftime("%Y-%m-%d %H:%M")
        if lang == "kz":
            return (
                f"# BRD (mock)\n\n" f"Уақыт: {ts}\n\n" f"**Мақсат:** {slots.get('goal', '—')}\n\n" f"**Ауқым:** {slots.get('scope', '—')}\n\n" f"**Ережелер:** {slots.get('rules', '—')}\n\n" f"**KPI:** {slots.get('kpi', '—')}\n\n" f"**Артефактілер:** {slots.get('artifacts', '—')}\n\n" f"---\n\n" f"Ескерту: бұл mock режимінде жасалды.")
        else:
            return (
                f"# BRD (mock)\n\n" f"Время: {ts}\n\n" f"**Цель:** {slots.get('goal', '—')}\n\n" f"**Scope:** {slots.get('scope', '—')}\n\n" f"**Бизнес-правила:** {slots.get('rules', '—')}\n\n" f"**KPI:** {slots.get('kpi', '—')}\n\n" f"**Артефакты:** {slots.get('artifacts', '—')}\n\n" f"---\n\n" f"Примечание: это сгенерировано в mock режиме.")

# ---------------------------
# REAL GROQ CLIENT
# ---------------------------
else:
    try:
        from groq import Groq

        MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
        print(f"🔧 Initializing Groq with model: {MODEL}")
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    except Exception as e:
        client = None
        print("Groq client init failed:", e)


    def _call_llm(messages, max_tokens=MAX_TOKENS):
        if client is None:
            raise RuntimeError("Groq client is not initialized.")
        for attempt in range(RETRIES):
            try:
                response = client.chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=TEMPERATURE
                )
                return response.choices[0].message.content
            except Exception as e:
                print("Groq CALL ERROR:", type(e), e)
                time.sleep(RETRY_BACKOFF * (attempt + 1))
        raise RuntimeError("Groq call failed after retries")


    def llm_detect_intent(text: str) -> Tuple[str, float, str]:
        system = (
            "You are an intent detector. Detect user's intent and language. "
            "Respond ONLY with a JSON object: {\"intent\":\"greeting|provide_requirements|help|free_form\", \"language\":\"ru|kz\"}"
        )
        messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]
        try:
            content_string = _call_llm(messages, max_tokens=120)
            parsed = json.loads(content_string)
            intent = parsed.get("intent", "unknown")
            lang = parsed.get("language", "ru")
            return intent, 0.9, lang

        except Exception as e:
            print("llm_detect_intent error:", type(e), e)
            lang = "kz" if any(word in text.lower() for word in ["мақсат", "ауқым", "сәлем", "иә", "жарайды"]) else "ru"
            return "unknown", 0.0, lang


    def _simple_kv_parse(text: str) -> Optional[dict]:
        # Попытка распарсить как JSON
        try:
            # Ищем JSON-объект в тексте (на случай, если LLM добавит лишний текст)
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                slots = json.loads(json_str)
                
                # Нормализация ключей (на всякий случай)
                normalized_slots = {}
                for k, v in slots.items():
                    k_lower = k.lower()
                    if 'goal' in k_lower: normalized_slots['goal'] = v
                    elif 'scope' in k_lower: normalized_slots['scope'] = v
                    elif 'rules' in k_lower: normalized_slots['rules'] = v
                    elif 'kpi' in k_lower: normalized_slots['kpi'] = v
                    elif 'artifact' in k_lower: normalized_slots['artifacts'] = v
                
                if normalized_slots:
                    return {"slots": normalized_slots, "intent": "provide_requirements", "confidence": 0.95}
        except json.JSONDecodeError:
            pass

        # Fallback: старый парсер для совместимости, если JSON не вернулся
        if text.strip().upper() == 'NONE':
            return None

        slots = {}
        empty_values = ['отсутствуют', 'не указано', 'none', 'нет', 'жоқ', '']
        
        current_key = None
        current_value = []

        for line in text.split('\n'):
            line = line.strip()
            if not line: continue
            
            # Проверяем, является ли строка ключом
            if ':' in line:
                parts = line.split(':', 1)
                potential_key = parts[0].strip().lower()
                
                # Если это один из наших ключей
                if any(k in potential_key for k in ['goal', 'scope', 'rules', 'kpi', 'artifacts', 'цель', 'мақсат', 'ауқым', 'область', 'ереже', 'правил', 'метрик', 'артефакт']):
                    # Сохраняем предыдущее значение
                    if current_key:
                        val = "\n".join(current_value).strip()
                        if val and val.lower() not in empty_values:
                             slots[current_key] = val
                    
                    # Определяем новый ключ
                    if 'goal' in potential_key or 'цель' in potential_key or 'мақсат' in potential_key: current_key = 'goal'
                    elif 'scope' in potential_key or 'көлем' in potential_key or 'область' in potential_key: current_key = 'scope'
                    elif 'rules' in potential_key or 'правил' in potential_key or 'ережелер' in potential_key: current_key = 'rules'
                    elif 'kpi' in potential_key or 'метрик' in potential_key or 'көрсеткіштер' in potential_key: current_key = 'kpi'
                    elif 'artifacts' in potential_key or 'артефакт' in potential_key or 'use case' in potential_key: current_key = 'artifacts'
                    
                    current_value = [parts[1].strip()]
                    continue
            
            # Если это продолжение значения (например, bullet point)
            if current_key:
                current_value.append(line)

        # Сохраняем последнее значение
        if current_key:
            val = "\n".join(current_value).strip()
            if val and val.lower() not in empty_values:
                slots[current_key] = val

        if slots:
            return {"slots": slots, "intent": "provide_requirements", "confidence": 0.9}
        return None


    def llm_extract_slots(text: str, existing: Dict[str, Optional[str]], lang: str = "ru") -> Dict[str, any]:
        system = (
            "You are a data extraction AI. Your task is to extract project requirements from the user's text (Russian or Kazakh) into a JSON object.\n"
            "Target fields: 'goal', 'scope', 'rules', 'kpi', 'artifacts'.\n"
            "Rules:\n"
            "1. Return ONLY a valid JSON object. No markdown formatting, no explanations.\n"
            "2. Extract ALL information from the text, even if it's in one long sentence.\n"
            "3. For 'goal': extract the main objective/purpose (мақсат/цель)\n"
            "4. For 'scope': extract boundaries, systems, departments (ауқым/scope/шегінде)\n"
            "5. For 'rules': extract business rules, constraints, requirements (ережелер/правила/міндетті)\n"
            "6. For 'kpi': extract metrics, targets, measurements (KPI/метрики/көрсеткіштер)\n"
            "7. For 'artifacts': extract required deliverables (артефактілер/артефакты)\n"
            "8. ONLY generate missing fields if user EXPLICITLY asks to invent/generate (keywords: 'придумай', 'сгенерируй', 'заполни сам', 'ойлап тап', 'өзің толтыр').\n"
            "9. If a slot is not mentioned, do not include it in the JSON.\n"
            "10. If no requirements are found and no request to invent, return an empty JSON {}.\n"
            "Example JSON: {\"goal\": \"...\", \"scope\": \"...\", \"rules\": \"- Rule 1\\n- Rule 2\", \"kpi\": \"...\", \"artifacts\": \"Use Case, BPMN\"}"
        )
        messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]

        debug_info = {
            "llm_used": True,
            "model_name": MODEL,
            "user_prompt": text,
            "system_prompt": system,
            "raw_llm_response": None,
            "parsed_result": None,
            "final_slots": existing,
            "error": None
        }

        try:
            raw_response = _call_llm(messages)
            debug_info["raw_llm_response"] = raw_response
            parsed = _simple_kv_parse(raw_response)
            debug_info["parsed_result"] = parsed

            if not parsed:
                return {"slots": existing, "next_question": None, "confidence": 0.0, "intent": "unknown",
                        "debug": debug_info}

            slots = parsed.get("slots", {})
            final_slots = dict(existing)
            for k, v in slots.items():
                # Обновляем, если значение новое или если старое было пустым
                if v:
                    final_slots[k] = v

            debug_info["final_slots"] = final_slots

            return {
                "slots": final_slots,
                "next_question": None,
                "confidence": float(parsed.get("confidence", 0.0) or 0.0),
                "intent": parsed.get("intent", "unknown"),
                "debug": debug_info
            }
        except Exception as e:
            debug_info["error"] = str(e)
            print("llm_extract_slots error:", type(e), e)
            return {"slots": existing, "next_question": None, "confidence": 0.0, "intent": "error", "debug": debug_info}


    def llm_generate_brd(slots: Dict[str, Optional[str]], lang: str = "ru") -> str:
        if lang == "kz":
            system = "Сен — BRD генераторы. Берілген слоттар бойынша қазақ тілінде markdown форматында BRD құрастыр. Түйіндерді қазақша атап көрсет: Мақсат, Ауқым, Ережелер, KPI, Артефактілер."
            kazakh_slots = {"Мақсат": slots.get('goal'), "Ауқым": slots.get('scope'), "Ережелер": slots.get('rules'),
                            "KPI": slots.get('kpi'), "Артефактілер": slots.get('artifacts')}
            user_content = json.dumps(kazakh_slots, ensure_ascii=False)
        else:
            system = "You are a BRD generator. Produce a markdown BRD given slots JSON. The document must be in Russian."
            user_content = json.dumps(slots, ensure_ascii=False)

        messages = [{"role": "system", "content": system}, {"role": "user", "content": user_content}]
        return _call_llm(messages)