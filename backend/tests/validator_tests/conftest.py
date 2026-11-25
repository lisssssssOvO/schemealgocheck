"""Общие хелперы тестов валидатора.

Функции лежат в conftest.py, чтобы все тестовые модули пакета
пользовались одним набором. Python не наследует пространство имён
conftest.py, поэтому модули импортируют их явно::

    from .conftest import codes, edge, node, terminator

pytest подхватывает этот файл автоматически, а относительный импорт
идёт в тот же самый модуль — двойной загрузки не происходит.
"""


def node(node_id: str, node_type: str, label: str | None = None) -> dict:
    """Узел в формате, который приходит с фронтенда."""
    return {
        "id": node_id,
        "type": node_type,
        "data": {"label": node_id if label is None else label},
    }


def edge(edge_id: str, source: str, target: str, label: str | None = None) -> dict:
    """Ребро; подпись нужна на выходах из блока «решение»."""
    result = {"id": edge_id, "source": source, "target": target}
    if label is not None:
        result["label"] = label
    return result


def terminator(node_id: str, text: str) -> dict:
    """Блок-терминатор: тип общий, роль задаётся надписью внутри."""
    return {"id": node_id, "type": "terminator", "data": {"label": text}}


def codes(errors: list[dict]) -> set[str]:
    return {error["code"] for error in errors}
