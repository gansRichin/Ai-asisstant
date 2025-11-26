# metrics_dashboard.py
import streamlit as st
from metrics_tracker import MetricsTracker
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

def render_metrics_dashboard():
    """Отображение dashboard с метриками производительности"""
    st.header("📊 Метрики эффективности NOVA")
    
    tracker = MetricsTracker()
    stats = tracker.get_statistics()
    
    if stats["total_sessions"] == 0:
        st.info("📭 Пока нет данных. Начните использовать NOVA для сбора метрик!")
        return
    
    # === KPI Cards ===
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="Всего сессий",
            value=stats["total_sessions"],
            delta=None
        )
    
    with col2:
        st.metric(
            label="Успешность",
            value=f"{stats['success_rate']}%",
            delta=f"+{stats['successful_sessions']} успешных"
        )
    
    with col3:
        st.metric(
            label="Среднее время BRD",
            value=f"{stats['avg_brd_time_sec']} сек",
            delta="Цель: < 5 мин" if stats['avg_brd_time_sec'] < 300 else "⚠️ Превышение"
        )
    
    with col4:
        st.metric(
            label="Полнота требований",
            value=f"{stats['avg_completeness_pct']}%",
            delta=None
        )
    
    st.markdown("---")
    
    # === Performance Metrics ===
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("⚡ Performance")
        perf_data = {
            "Метрика": ["Среднее время сессии", "Среднее кол-во сообщений", "Публикаций в Confluence"],
            "Значение": [
                f"{stats['avg_duration_sec']} сек",
                f"{stats['avg_messages']} сообщений",
                f"{stats['confluence_publishes']} раз"
            ]
        }
        st.table(perf_data)
        
        # Проверка соответствия SLA
        if stats['avg_brd_time_sec'] < 300:
            st.success("✅ SLA выполнен: время генерации BRD < 5 минут")
        else:
            st.warning("⚠️ SLA не выполнен: время генерации BRD превышает 5 минут")
    
    with col2:
        st.subheader("👥 Usability")
        
        # Gauge chart для успешности
        fig = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=stats['success_rate'],
            domain={'x': [0, 1], 'y': [0, 1]},
            title={'text': "Успешность диалогов (%)"},
            delta={'reference': 80, 'increasing': {'color': "green"}},
            gauge={
                'axis': {'range': [None, 100]},
                'bar': {'color': "darkblue"},
                'steps': [
                    {'range': [0, 50], 'color': "lightgray"},
                    {'range': [50, 80], 'color': "yellow"},
                    {'range': [80, 100], 'color': "lightgreen"}
                ],
                'threshold': {
                    'line': {'color': "red", 'width': 4},
                    'thickness': 0.75,
                    'value': 80
                }
            }
        ))
        fig.update_layout(height=300)
        st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")
    
    # === Business Impact ===
    st.subheader("💼 Бизнес-эффект")
    
    # Расчет экономии времени
    avg_manual_time = 120  # минут на ручное создание BRD
    avg_nova_time = stats['avg_duration_sec'] / 60  # в минутах
    time_saved_per_session = avg_manual_time - avg_nova_time
    total_time_saved = time_saved_per_session * stats['successful_sessions']
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric(
            label="Экономия времени на 1 BRD",
            value=f"{round(time_saved_per_session, 1)} мин",
            delta=f"{round((time_saved_per_session / avg_manual_time) * 100, 1)}% эффективнее"
        )
    
    with col2:
        st.metric(
            label="Общая экономия времени",
            value=f"{round(total_time_saved / 60, 1)} часов",
            delta=f"{stats['successful_sessions']} BRD создано"
        )
    
    with col3:
        automation_rate = (stats['successful_sessions'] / stats['total_sessions'] * 100) if stats['total_sessions'] > 0 else 0
        st.metric(
            label="Уровень автоматизации",
            value=f"{round(automation_rate, 1)}%",
            delta="Без участия аналитика"
        )
    
    # === Recommendations ===
    st.markdown("---")
    st.subheader("💡 Рекомендации")
    
    recommendations = []
    
    if stats['success_rate'] < 80:
        recommendations.append("⚠️ Успешность диалогов ниже целевой (80%). Рекомендуется улучшить промпты LLM.")
    
    if stats['avg_brd_time_sec'] > 300:
        recommendations.append("⚠️ Время генерации BRD превышает 5 минут. Рекомендуется оптимизация.")
    
    if stats['avg_completeness_pct'] < 90:
        recommendations.append("⚠️ Средняя полнота требований ниже 90%. Рекомендуется улучшить сбор данных.")
    
    if not recommendations:
        st.success("✅ Все метрики в пределах нормы! Система работает эффективно.")
    else:
        for rec in recommendations:
            st.warning(rec)


def render_quality_metrics(quality_results: dict):
    """Отображение метрик качества требований"""
    st.subheader("🎯 Качество требований")
    
    # Общий балл
    score = quality_results.get("overall_score", 0)
    badge = get_quality_badge(score)
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.metric(
            label="Общий балл качества",
            value=f"{score}/100",
            delta=badge
        )
    
    with col2:
        # Progress bar для каждого критерия
        criteria = {
            "Полнота": quality_results["completeness"]["score"],
            "Цель": quality_results["goal_quality"]["score"],
            "Scope": quality_results["scope_quality"]["score"],
            "Правила": quality_results["rules_quality"]["score"],
            "KPI": quality_results["kpi_quality"]["score"]
        }
        
        for criterion, value in criteria.items():
            st.progress(value / 100, text=f"{criterion}: {value}%")
    
    # Рекомендации
    if quality_results.get("recommendations"):
        with st.expander("📋 Рекомендации по улучшению"):
            for rec in quality_results["recommendations"]:
                st.write(f"• {rec}")


def get_quality_badge(score: float) -> str:
    """Получение бейджа качества"""
    if score >= 90:
        return "🏆 Отлично"
    elif score >= 70:
        return "✅ Хорошо"
    elif score >= 50:
        return "⚠️ Удовлетворительно"
    else:
        return "❌ Требует доработки"
