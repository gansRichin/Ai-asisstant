# diagram_generator.py
import matplotlib.pyplot as plt
import networkx as nx
import io
import streamlit as st
from datetime import datetime


def generate_use_case_diagram(slots: dict) -> bytes:
    """
    Создает Use Case диаграмму на основе слотов и возвращает ее в виде байтов.
    """
    goal = slots.get('goal', 'Процесс')
    scope = slots.get('scope', 'Система')

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.text(0.1, 0.8, "Актор: Сотрудник / Клиент", ha="center", va="center", fontsize=12,
            bbox=dict(boxstyle="round,pad=0.5", facecolor="lightblue", alpha=0.8))
    ax.text(0.5, 0.8, f"Система: {scope}", ha="center", va="center", fontsize=12,
            bbox=dict(boxstyle="round,pad=0.5", facecolor="lightgreen", alpha=0.8))
    ax.text(0.9, 0.8, "Актор: AI-аналитик", ha="center", va="center", fontsize=12,
            bbox=dict(boxstyle="round,pad=0.5", facecolor="lightcoral", alpha=0.8))

    # Основной Use Case
    ax.text(0.5, 0.4, f"Use Case:\n{goal}", ha="center", va="center", fontsize=11,
            bbox=dict(boxstyle="round,pad=0.5", facecolor="lightyellow"))

    # Связи
    ax.arrow(0.2, 0.75, 0.2, -0.25, head_width=0.03, head_length=0.05, fc='black', ec='black')
    ax.arrow(0.8, 0.75, -0.2, -0.25, head_width=0.03, head_length=0.05, fc='black', ec='black')

    ax.set_title(f"Use Case диаграмма для: {scope}", fontsize=14)
    ax.axis("off")

    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight")
    buf.seek(0)
    return buf.getvalue()


def generate_bpmn_from_slots(slots: dict) -> bytes:
    """
    Создает простую BPMN-диаграмму на основе слотов.
    """
    G = nx.DiGraph()

    # Добавляем узлы с их типами для визуализации
    G.add_node("Start", label="Начало", shape='box', color='lightgreen')
    G.add_node("Goal", label=f"Цель:\n{slots.get('goal', 'Цель не указана')}", shape='box', color='lightblue')
    G.add_node("Scope", label=f"Scope:\n{slots.get('scope', 'Scope не указан')}", shape='box', color='lightblue')
    G.add_node("Rules", label=f"Правила:\n{slots.get('rules', 'Правила не указаны')}", shape='diamond', color='yellow')
    G.add_node("KPI", label=f"KPI:\n{slots.get('kpi', 'KPI не указаны')}", shape='box', color='lightblue')
    G.add_node("End", label="Конец", shape='box', color='salmon')

    # Добавляем ребра (поток)
    G.add_edges_from([
        ("Start", "Goal"),
        ("Goal", "Scope"),
        ("Scope", "Rules"),
        ("Rules", "KPI"),
        ("KPI", "End")
    ])

    pos = nx.spring_layout(G, seed=42)  # для воспроизводимости
    plt.figure(figsize=(10, 7))

    # Рисуем узлы и ребра
    node_colors = [data['color'] for node, data in G.nodes(data=True)]
    nx.draw(G, pos, with_labels=False, node_size=5000, node_color=node_colors, font_size=10, arrows=True,
            arrowstyle='->', arrowsize=20)

    # Добавляем подписи
    node_labels = {node: data['label'] for node, data in G.nodes(data=True)}
    nx.draw_networkx_labels(G, pos, labels=node_labels, font_size=9)

    plt.title("BPMN диаграмма (на основе требований)", fontsize=16)
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight")
    buf.seek(0)
    return buf.getvalue()


def generate_artifacts_md(answers: dict) -> str:
    """
    Генерация артефактов из текстовых ответов формы.
    """
    goal = answers.get("Цель") or answers.get("goal") or "—"
    scope = answers.get("Scope") or answers.get("scope") or "—"
    rules = answers.get("Бизнес-правила") or answers.get("rules") or "—"
    kpi = answers.get("KPI") or answers.get("kpi") or "—"
    artifacts = answers.get("Артефакты") or answers.get("artifacts") or "—"

    return f"""
    ### Артефакты из формы

    **User Stories**
    - Как сотрудник, я хочу {goal}, чтобы достичь бизнес-цели.
    - Как владелец процесса, я хочу охватить {scope}, чтобы определить границы проекта.
    - Как риск-менеджер, я хочу соблюдать правила: {rules}, чтобы снизить риски.

    **Use Case**
    - Акторы: Сотрудник, AI-аналитик
    - Цель: {goal}
    - Scope: {scope}
    - KPI: {kpi}
    - Артефакты: {artifacts}
    """


def render_artifacts_from_excel(df) -> str:
    # ... (эта функция остается без изменений)
    stories = []
    for _, row in df.iterrows():
        client_id = row.get("Уникальный идентификатор клиента", "")
        amount = row.get("Сумма совершённого перевода", "")
        fraud_flag = row.get(
            "Размеченные транзакции(переводы), где 1 - мошенническая операция , 0 - чистая", ""
        )

        if not client_id or not amount:
            continue

        story = f"Как клиент {client_id}, я хочу выполнить перевод на сумму {amount}, чтобы завершить операцию."
        if fraud_flag == 1 or fraud_flag == "1":
            story += " ⚠️ Эта транзакция отмечена как мошенническая."
        stories.append(story)

    if not stories:
        return "📂 В файле нет данных для генерации артефактов."

    max_show = 50
    if len(stories) > max_show:
        return "### Артефакты из Excel\n\n" + "\n".join(
            [f"- {s}" for s in stories[:max_show]]) + f"\n\n...и ещё {len(stories) - max_show} строк"
    else:
        return "### Артефакты из Excel\n\n" + "\n".join([f"- {s}" for s in stories])