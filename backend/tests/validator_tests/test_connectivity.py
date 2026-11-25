"""Проверки связности и циклов на обратных дугах.

Достижимость «Конца» и отсутствие островов
(``end_unreachable``, ``unreachable_node``), цикл без тела
и частичное пересечение циклов, а также игнорирование
комментариев и соединителей в этих проверках.
"""

from app.services.validator import validate_schema
from .conftest import node, edge, codes


def test_unreachable_node_is_reported() -> None:
    """Блок, не соединённый с потоком, остаётся ошибкой."""
    nodes = [
        node("start", "start"),
        node("a", "process"),
        node("island", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "a"),
        edge("e2", "a", "end1"),
        edge("e3", "island", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    unreachable = {
        e["element_id"] for e in errors if e["code"] == "unreachable_node"
    }
    assert "island" in unreachable, f"остров должен остаться ошибкой: {errors}"


def test_cycle_decision_process_decision() -> None:
    """Цикл с телом: decision -> process -> обратно в decision."""
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("p", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("c1", "start", "d"),
        edge("c2", "d", "p", "нет"),
        edge("c3", "p", "d"),
        edge("c4", "d", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"цикл с телом должен быть корректен: {errors}"
    assert "cycle_without_body" not in codes(errors)


def test_decision_cycle_without_body_is_detected() -> None:
    """Цикл decision на себя остаётся пустым — правило 13."""
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("end1", "end"),
    ]
    edges = [
        edge("c1", "start", "d"),
        edge("c2", "d", "d", "повтор"),
        edge("c3", "d", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert "cycle_without_body" in codes(errors), (
        f"цикл decision -> decision без тела: {errors}"
    )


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


def test_connector_inside_cycle_is_valid() -> None:
    """Соединитель внутри цикла не мешает обнаружить цикл как валидный."""
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("p1", "process"),
        node("c1", "connector"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d"),
        edge("e2", "d", "p1", "нет"),
        edge("e3", "p1", "c1"),
        edge("e4", "c1", "d"),  # обратная дуга через соединитель
        edge("e5", "d", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"цикл через соединитель корректен: {errors}"


def test_connector_self_loop_is_not_cycle_without_body() -> None:
    """Петля соединителя на себя — не «цикл без тела».

    Проверка cycle_without_body относится только к decision.
    """
    nodes = [
        node("start", "start"),
        node("c1", "connector"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c1", "c1"),
        edge("e3", "c1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "cycle_without_body" not in codes(errors), errors


def test_comment_self_loop_is_ignored() -> None:
    """Петля комментария на себя не считается циклом."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        node("c1", "comment"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "c1", "c1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"петля комментария не должна давать ошибок: {errors}"


def test_comment_is_not_a_flow_block() -> None:
    """Комментарий — визуальная аннотация, а не блок алгоритма.

    Он не участвует ни в проверках степени, ни в достижимости,
    ни в поиске циклов. Изолированный комментарий не даёт
    ошибки unreachable_node.
    """
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        node("c1", "comment"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"комментарий не должен давать ошибок: {errors}"
    assert "unreachable_node" not in codes(errors)


def test_isolated_connector_is_not_unreachable() -> None:
    """Изолированный соединитель не считается «островом».

    Он не блок алгоритма, поэтому требование достижимости
    к нему не применяется.
    """
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        node("c1", "connector"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"изолированный соединитель не должен давать ошибок: {errors}"
    assert "unreachable_node" not in codes(errors)


def test_comment_with_edges_is_ignored() -> None:
    """Ребро, касающееся комментария, не создаёт потока управления.

    Даже если старая схема соединила комментарий с блоком, это ребро
    не должно влиять на степени и достижимость реальных блоков.
    """
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        node("c1", "comment"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "c1", "p1"),  # комментарий «подключён» к блоку
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"связь с комментарием не должна влиять: {errors}"
