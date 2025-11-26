def render_artifacts_md(answers: dict) -> str:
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
    """
    Генерация артефактов из Excel/CSV (DataFrame).
    Фильтруем пустые строки и ограничиваем вывод.
    """
    stories = []
    for _, row in df.iterrows():
        client_id = row.get("Уникальный идентификатор клиента", "")
        amount = row.get("Сумма совершённого перевода", "")
        fraud_flag = row.get(
            "Размеченные транзакции(переводы), где 1 - мошенническая операция , 0 - чистая", ""
        )

        # фильтруем пустые строки
        if not client_id or not amount:
            continue

        story = f"Как клиент {client_id}, я хочу выполнить перевод на сумму {amount}, чтобы завершить операцию."
        if fraud_flag == 1 or fraud_flag == "1":
            story += " ⚠️ Эта транзакция отмечена как мошенническая."
        stories.append(story)

    if not stories:
        return "📂 В файле нет данных для генерации артефактов."

    # ограничим вывод, чтобы не было 10к строк
    max_show = 50
    if len(stories) > max_show:
        return "### Артефакты из Excel\n\n" + "\n".join([f"- {s}" for s in stories[:max_show]]) + f"\n\n...и ещё {len(stories)-max_show} строк"
    else:
        return "### Артефакты из Excel\n\n" + "\n".join([f"- {s}" for s in stories])