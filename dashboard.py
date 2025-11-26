import streamlit as st
import re
import os
import time
from dotenv import load_dotenv

# Загружаем переменные окружения из файла .env, если он существует
load_dotenv(".env")

from dialog_engine import handle_user_input, missing_slots
from brd_generator import render_brd, render_user_stories
from dialog_engine_llm import USE_LLM, MODEL as LLM_MODEL_NAME
from artifact_generator import render_artifacts_md
from diagram_generator import generate_use_case_diagram, generate_bpmn_from_slots
from confluence_api import publish_to_confluence
from metrics_tracker import MetricsTracker, measure_time
from quality_validator import RequirementsQualityValidator
from metrics_dashboard import render_metrics_dashboard, render_quality_metrics
import uuid

# --- Настройка страницы и заголовка ---
st.set_page_config(page_title="NOVA", layout="wide")

# --- Tabs для навигации ---
tab1, tab2 = st.tabs(["💬 Диалог", "📊 Метрики"])

with tab1:
    st.title("🤖 NOVA")
    st.caption("Пишите свободно. Бот распознаёт контекст, собирает требования и формирует BRD.")

    # --- Инициализация сессии ---
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "slots" not in st.session_state:
        st.session_state.slots = {"goal": None, "scope": None, "rules": None, "kpi": None, "artifacts": None}
    if "last_bot_prompt" not in st.session_state:
        st.session_state.last_bot_prompt = None
    if "lang" not in st.session_state:
        st.session_state.lang = "ru"
    if "debug" not in st.session_state:
        st.session_state.debug = {}
    if "metrics_tracker" not in st.session_state:
        st.session_state.metrics_tracker = MetricsTracker()
    if "quality_validator" not in st.session_state:
        st.session_state.quality_validator = RequirementsQualityValidator()
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())[:8]
        st.session_state.metrics_tracker.start_session(st.session_state.session_id)
    if "quality_results" not in st.session_state:
        st.session_state.quality_results = None

    # --- Отображение истории сообщений ---
    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    # --- Боковая панель ---
    st.sidebar.header("🐞 Отладочная информация")
    llm_mode = "Включен (Groq)" if USE_LLM else "Выключен (Mock)"
    st.sidebar.info(f"Режим LLM: {llm_mode}")
    st.sidebar.info(f"Текущий язык диалога: `{st.session_state.lang.upper()}`")
    st.sidebar.info(f"ID сессии: `{st.session_state.session_id}`")

    # --- Статус систем ---
    st.sidebar.subheader("🔌 Статус систем")
    groq_status = "✅ Подключен" if os.getenv("GROQ_API_KEY") else "❌ Не настроен"
    conf_status = "✅ Подключен" if os.getenv("CONFLUENCE_API_TOKEN") else "❌ Не настроен"
    st.sidebar.text(f"LLM (Groq): {groq_status}")
    st.sidebar.text(f"Confluence: {conf_status}")

    # --- Метрики качества в sidebar ---
    if st.session_state.quality_results:
        st.sidebar.markdown("---")
        st.sidebar.subheader("🎯 Качество требований")
        score = st.session_state.quality_results["overall_score"]
        badge = st.session_state.quality_validator.get_quality_badge(score)
        st.sidebar.metric("Общий балл", f"{score}/100", delta=badge)

    # --- Ввод пользователя и обработка ---
    user_msg = st.chat_input("Опишите задачу или начните разговор...")

    if user_msg:
        # Логирование сообщения
        st.session_state.metrics_tracker.log_message()
        
        st.session_state.messages.append({"role": "user", "content": user_msg})
        
        # Измерение времени обработки
        start_time = time.time()
        result = handle_user_input(
            user_msg,
            st.session_state.slots,
            st.session_state.last_bot_prompt
        )
        processing_time = (time.time() - start_time) * 1000

        st.session_state.slots = result.get("updated_slots", st.session_state.slots)
        st.session_state.last_bot_prompt = result.get("reply")
        st.session_state.lang = result.get("lang", st.session_state.lang)
        st.session_state.debug = result.get("debug", {})
        
        # Обновление метрик
        st.session_state.metrics_tracker.update_slots(st.session_state.slots)
        st.session_state.metrics_tracker.log_llm_call(processing_time)
        
        # Валидация качества
        st.session_state.quality_results = st.session_state.quality_validator.validate_all(st.session_state.slots)
        
        # --- Вывод отладки в консоль ---
        print("\n--- DEBUG INFO ---")
        print(f"User Message: {user_msg}")
        print(f"Intent: {result.get('intent')}")
        print(f"Slots: {st.session_state.slots}")
        print(f"Processing Time: {processing_time:.2f}ms")
        if st.session_state.quality_results:
            print(f"Quality Score: {st.session_state.quality_results['overall_score']}")
        print("------------------\n")

        if result.get("generate_now"):
            # Генерируем контент с измерением времени
            brd_start = time.time()
            brd_content = render_brd(st.session_state.slots, lang=st.session_state.lang)
            brd_time = time.time() - brd_start
            
            st.session_state.metrics_tracker.log_brd_generation(brd_time)
            
            artifacts_md = render_artifacts_md(st.session_state.slots)

            with st.chat_message("assistant"):
                st.markdown(result.get("reply"))
                st.markdown(brd_content)
                st.markdown("---")
                st.markdown(artifacts_md)
                
                # Показываем качество требований
                if st.session_state.quality_results:
                    render_quality_metrics(st.session_state.quality_results)

            st.session_state.messages.append({"role": "assistant", "content": brd_content})
            st.session_state.last_bot_prompt = None
            
            # Автоматически завершаем и сохраняем сессию
            st.session_state.metrics_tracker.end_session(success=True)
            print(f"✅ Session {st.session_state.session_id} saved!")
            
            # Сохраняем состояние для кнопки публикации
            st.session_state.last_brd_content = brd_content
            st.session_state.last_brd_title = f"BRD: {st.session_state.slots.get('goal', 'Без названия')}"
            
            st.rerun()
        else:
            # Отображаем ответ бота
            with st.chat_message("assistant"):
                st.markdown(result.get("reply"))
            st.session_state.messages.append({"role": "assistant", "content": result.get("reply")})
            st.rerun()

    # --- Кнопка публикации (появляется после генерации) ---
    if "last_brd_content" in st.session_state and st.session_state.last_brd_content:
        st.info("💡 BRD сгенерирован. Вы можете опубликовать его в Confluence.")
        if st.button("📤 Опубликовать последний BRD в Confluence"):
             with st.spinner("Публикую..."):
                success = publish_to_confluence(st.session_state.last_brd_title, st.session_state.last_brd_content)
                st.session_state.metrics_tracker.log_confluence_publish(success)
                if success:
                    st.success(f"✅ Опубликовано: '{st.session_state.last_brd_title}'")
                    # Ссылка на страницу (примерная, так как API не возвращает URL напрямую, но мы знаем базу)
                    page_url = f"{os.getenv('CONFLUENCE_BASE_URL')}/spaces/{os.getenv('CONFLUENCE_SPACE_KEY').replace('~', '')}/pages"
                    st.markdown(f"[Открыть в Confluence]({page_url})")
                else:
                    st.error("❌ Ошибка публикации")


    # --- Кнопки действий (Sidebar) ---
    st.sidebar.header("🛠️ Действия")

    if st.sidebar.button("📄 Сгенерировать BRD и артефакты (Вручную)"):
        if all(st.session_state.slots.values()):
            brd_result = measure_time(render_brd, st.session_state.slots, lang=st.session_state.lang)
            brd_content = brd_result["result"]
            brd_time = brd_result["elapsed_seconds"]
            
            st.session_state.metrics_tracker.log_brd_generation(brd_time)
            
            artifacts_md = render_artifacts_md(st.session_state.slots)
            quality_results = st.session_state.quality_validator.validate_all(st.session_state.slots)
            st.session_state.quality_results = quality_results

            st.subheader("📄 Business Requirements Document")
            st.markdown(brd_content)
            render_quality_metrics(quality_results)

            st.subheader("📄 User Stories")
            user_stories = render_user_stories(st.session_state.slots, lang=st.session_state.lang)
            st.markdown(user_stories)

            st.subheader("📊 Use Case диаграмма")
            try:
                use_case_img = generate_use_case_diagram(st.session_state.slots)
                st.image(use_case_img, caption="Use Case диаграмма", width=600)
            except Exception as e:
                st.error(f"Ошибка генерации Use Case: {e}")

            st.subheader("📈 BPMN диаграмма")
            try:
                bpmn_img = generate_bpmn_from_slots(st.session_state.slots)
                st.image(bpmn_img, caption="BPMN диаграмма", width=600)
            except Exception as e:
                st.error(f"Ошибка генерации BPMN: {e}")

            st.success(f"✅ Готово! BRD сгенерирован за {brd_time:.3f} сек.")
            
            # Сохраняем для публикации
            st.session_state.last_brd_content = brd_content
            st.session_state.last_brd_title = f"BRD: {st.session_state.slots.get('goal', 'Без названия')}"

            col1, col2, col3 = st.columns(3)
            with col1:
                st.download_button("📥 Скачать BRD.md", brd_content, "BRD.md", "text/markdown")
            with col2:
                st.download_button("📥 Скачать Artifacts.md", artifacts_md, "Artifacts.md", "text/markdown")
            with col3:
                if st.button("📤 Опубликовать в Confluence", key="sidebar_publish"):
                    title = f"BRD: {st.session_state.slots.get('goal', 'Без названия')}"
                    with st.spinner("Публикую..."):
                        success = publish_to_confluence(title, brd_content)
                        st.session_state.metrics_tracker.log_confluence_publish(success)
                        if success:
                            st.success(f"✅ Опубликовано: '{title}'")
                        else:
                            st.error("❌ Ошибка публикации")
        else:
            need = ", ".join(missing_slots(st.session_state.slots))
            st.warning(f"Не хватает: {need}")

    if st.sidebar.button("🔄 Сброс"):
        st.session_state.metrics_tracker.end_session(success=all(st.session_state.slots.values()))
        
        st.session_state.messages = []
        st.session_state.slots = {k: None for k in st.session_state.slots.keys()}
        st.session_state.last_bot_prompt = None
        st.session_state.lang = "ru"
        st.session_state.debug = {}
        st.session_state.quality_results = None
        st.session_state.last_brd_content = None
        
        st.session_state.session_id = str(uuid.uuid4())[:8]
        st.session_state.metrics_tracker.start_session(st.session_state.session_id)
        st.rerun()

# --- Tab 2: Метрики ---
with tab2:
    render_metrics_dashboard()