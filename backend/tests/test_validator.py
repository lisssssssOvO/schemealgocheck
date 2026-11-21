"""Тесты валидатора схем по ГОСТ 19.701-90."""

from app.services.validator import validate_schema


def node(node_id: str, node_type: str) -> dict:
    """Узел в формате, который приходит с фронтенда."""
    return {"id": node_id, "type": node_type, "data": {"label": node_id}}


def edge(edge_id: str, source: str, target: str, label: str | None = None) -> dict:
    """Ребро; подпись нужна на выходах из блока «решение»."""
    result = {"id": edge_id, "source": source, "target": target}
    if label is not None:
        result["label"] = label
    return result


def codes(errors: list[dict]) -> set[str]:
    return {error["code"] for error in errors}


def test_valid_schema_has_no_errors() -> None:
    """Корректная схема: начало, процесс, решение с двумя ветвями, два конца."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("d1", "decision"),
        node("p2", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "d1"),
        edge("e3", "d1", "p2", "да"),
        edge("e4", "d1", "end2", "нет"),
        edge("e5", "p2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"ожидалось отсутствие ошибок, получено: {errors}"


def test_missing_start() -> None:
    """Без блока «начало» схема некорректна."""
    nodes = [node("p1", "process"), node("end1", "end")]
    edges = [edge("e1", "p1", "end1")]

    errors = validate_schema(nodes, edges)

    assert "start_missing" in codes(errors)
    assert errors[0]["element_id"] is None


def test_missing_end() -> None:
    """Без блока «конец» схема некорректна."""
    nodes = [node("start", "start"), node("p1", "process")]
    edges = [edge("e1", "start", "p1")]

    errors = validate_schema(nodes, edges)

    assert "end_missing" in codes(errors)


def test_decision_requires_labelled_branches() -> None:
    """У решения минимум две ветви, и каждая подписана."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2"),  # подписи нет
    ]

    errors = validate_schema(nodes, edges)

    label_errors = [
        error for error in errors if error["code"] == "decision_label_missing"
    ]
    assert len(label_errors) == 1
    assert label_errors[0]["element_id"] == "e3"

    # Пустая строка как подпись тоже не считается подписью.
    edges[2]["label"] = "   "
    errors = validate_schema(nodes, edges)
    assert "decision_label_missing" in codes(errors)

    # Одной исходящей ветви мало.
    single = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
    ]
    single_edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
    ]

    errors = validate_schema(single, single_edges)

    outgoing_errors = [e for e in errors if e["code"] == "decision_outgoing"]
    assert len(outgoing_errors) == 1
    assert outgoing_errors[0]["element_id"] == "d1"


def test_nested_cycles_are_valid() -> None:
    """Вложенные циклы корректны: внутренний целиком лежит во внешнем.

    Схема: начало -> решение d1; «нет» -> a -> решение d2;
    «нет» -> b -> обратно в d2; «да» -> обратно в d1; «да» -> конец.
    Внутренний цикл (d2, b) вложен во внешний (d1, a, d2, b).
    """
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("a", "process"),
        node("d2", "decision"),
        node("b", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "a", "нет"),
        edge("e3", "a", "d2"),
        edge("e4", "d2", "b", "нет"),
        edge("e5", "b", "d2"),  # обратная дуга внутреннего цикла
        edge("e6", "d2", "d1", "да"),  # обратная дуга внешнего цикла
        edge("e7", "d1", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"вложенные циклы должны проходить, получено: {errors}"
    assert "cycles_partial_overlap" not in codes(errors)


def test_partially_overlapping_cycles() -> None:
    """Циклы, у которых общий узел, но нет вложенности, — ошибка."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("p2", "process"),
        node("p3", "process"),
        node("p4", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "p2"),
        # первый цикл: p2 -> p3 -> p2
        edge("e3", "p2", "p3"),
        edge("e4", "p3", "p2"),
        # второй цикл: p2 -> p4 -> p4... пересекается с первым по p2
        edge("e5", "p2", "p4"),
        edge("e6", "p4", "p2"),
        edge("e7", "p3", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "cycles_partial_overlap" in codes(errors), f"коды ошибок: {codes(errors)}"


def test_cycle_with_body_is_valid() -> None:
    """Цикл с телом проходит проверки: обратная дуга не считается входом.

    Схема: начало -> решение; «нет» -> тело цикла -> обратно в решение;
    «да» -> конец. У блока тела ровно один обычный вход и один выход,
    у решения один вход и две подписанные ветви.
    """
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("p1", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "p1", "нет"),
        edge("e3", "p1", "d1"),  # обратная дуга
        edge("e4", "d1", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"цикл с телом должен проходить, получено: {errors}"


def test_cycle_without_body_and_dangling_edge() -> None:
    """Цикл из одного decision на себя и ребро в несуществующий узел."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "d1", "повтор"),
        edge("e3", "d1", "end1", "да"),
        edge("e4", "d1", "ghost", "нет"),  # узла ghost не существует
    ]

    errors = validate_schema(nodes, edges)

    assert "cycle_without_body" in codes(errors)
    assert "dangling_edge" in codes(errors)

    dangling = [e for e in errors if e["code"] == "dangling_edge"]
    assert dangling[0]["element_id"] == "e4"
