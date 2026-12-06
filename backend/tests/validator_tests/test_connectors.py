"""Проверки соединителей (точек разрыва) и комментариев."""

from app.services.validator import validate_schema
from .conftest import node, edge, codes


def placed(node_id: str, node_type: str, label: str, x: float, y: float) -> dict:
    """Узел с координатами и размерами — нужно для привязки комментария."""
    return {
        "id": node_id,
        "type": node_type,
        "position": {"x": x, "y": y},
        "width": 150 if node_type != "comment" else 100,
        "height": 64 if node_type in {"start", "end"} else 60,
        "data": {"label": label, "nodeType": node_type},
    }


def placeable_schema() -> tuple[list, list]:
    """Начало, процесс и конец с координатами."""
    nodes = [
        placed("start", "start", "Начало", 300, 40),
        placed("p1", "process", "Работа", 300, 200),
        placed("end1", "end", "Конец", 300, 380),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]
    return nodes, edges


def pair_schema() -> tuple[list, list]:
    """Пара соединителей «A»: вход в первый, выход из второго."""
    nodes = [
        node("start", "start"),
        node("c1", "connector", "A"),
        node("c2", "connector", "A"),
        node("p1", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c2", "p1"),
        edge("e3", "p1", "end1"),
    ]
    return nodes, edges


def test_connector_pair_links_two_parts_of_schema() -> None:
    """Склейка пары «A» делает вторую часть достижимой."""
    nodes, edges = pair_schema()

    errors = validate_schema(nodes, edges)

    assert errors == [], f"пара соединителей должна проходить: {errors}"


def test_connector_pair_removes_unreachable_error() -> None:
    """Без склейки блок p1 был бы недостижим."""
    nodes, edges = pair_schema()

    errors = validate_schema(nodes, edges)

    reachable_errors = [
        e for e in errors if e["code"] == "unreachable_node"
    ]
    assert reachable_errors == [], errors


def test_connector_without_pair_is_unmatched() -> None:
    """Одиночный именованный соединитель — ошибка."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("c1", "connector", "A"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "c1"),
        edge("e3", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    unmatched = [e for e in errors if e["code"] == "connector_unmatched"]
    assert unmatched, errors
    assert unmatched[0]["element_id"] == "c1", unmatched
    assert "A" in unmatched[0]["message"], unmatched


def test_three_connectors_with_same_name_are_duplicate() -> None:
    """Больше двух соединителей с одним именем — ошибка."""
    nodes = [
        node("start", "start"),
        node("c1", "connector", "A"),
        node("c2", "connector", "A"),
        node("c3", "connector", "A"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c2", "end1"),
        edge("e3", "c3", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    duplicate = [e for e in errors if e["code"] == "connector_duplicate"]
    assert duplicate, errors
    assert "A" in duplicate[0]["message"], duplicate


def test_connector_with_input_and_output_is_mixed() -> None:
    """Соединитель не может одновременно иметь вход и выход."""
    nodes = [
        node("start", "start"),
        node("c1", "connector", "A"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    mixed = [e for e in errors if e["code"] == "connector_mixed_direction"]
    assert mixed, errors
    assert mixed[0]["element_id"] == "c1", mixed


def test_connector_without_edges_is_empty() -> None:
    """Соединитель без связей висит в воздухе."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("c1", "connector", "A"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    empty = [e for e in errors if e["code"] == "connector_empty"]
    assert empty, errors
    assert empty[0]["element_id"] == "c1", empty


def test_connector_with_several_inputs_is_valid() -> None:
    """Несколько входов и ноль выходов — допустимая форма."""
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("p1", "process"),
        node("p2", "process"),
        node("c1", "connector", "merge"),
        node("c2", "connector", "merge"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d"),
        edge("e2", "d", "p1", "да"),
        edge("e3", "d", "p2", "нет"),
        edge("e4", "p1", "c1"),
        edge("e5", "p2", "c1"),
        edge("e6", "c2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    connector_errors = [
        e
        for e in errors
        if e["code"].startswith("connector_") or e["code"] == "empty_node_label"
    ]
    assert connector_errors == [], errors


def test_anonymous_connector_gets_empty_label_only() -> None:
    """У соединителя обязателен текст, но пары он по-прежнему не требует."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("c1", "connector", ""),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "c1"),
        edge("e3", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    empty = [
        e
        for e in errors
        if e["code"] == "empty_node_label" and e["element_id"] == "c1"
    ]
    assert empty, errors
    assert "connector_unmatched" not in codes(errors), errors


def test_connector_name_is_case_insensitive() -> None:
    """«A» и « a » — одна пара."""
    nodes = [
        node("start", "start"),
        node("c1", "connector", "A"),
        node("c2", "connector", " a "),
        node("p1", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c2", "p1"),
        edge("e3", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "connector_unmatched" not in codes(errors), errors
    assert errors == [], f"пара с разным регистром: {errors}"


def test_connector_is_not_checked_for_unreachable() -> None:
    """Соединитель исключён из проверки достижимости."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("c1", "connector", "A"),
        node("c2", "connector", "A"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "p1", "c1"),
        edge("e4", "c2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    unreachable = [
        e for e in errors if e["code"] == "unreachable_node"
    ]
    assert unreachable == [], errors


# --- Комментарии ----------------------------------------------------


def test_comment_does_not_affect_validation() -> None:
    """Комментарий не мешает корректной схеме."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("cm", "comment", "Пояснение"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"комментарий не должен давать ошибок: {errors}"


def test_empty_comment_text_is_reported() -> None:
    """У комментария обязателен текст — своя ошибка empty_comment_text."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("cm", "comment", ""),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    empty = [e for e in errors if e["code"] == "empty_comment_text"]
    assert empty, errors
    assert empty[0]["element_id"] == "cm", empty
    assert "не содержит текста" in empty[0]["message"], empty[0]
    # Для комментария не должно быть общей ошибки пустого блока.
    assert "empty_node_label" not in codes(errors), errors


def test_comment_with_spaces_only_is_empty() -> None:
    """Подпись из одних пробелов считается пустой."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("cm", "comment", "   "),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    empty = [e for e in errors if e["code"] == "empty_comment_text"]
    assert empty, errors
    assert empty[0]["element_id"] == "cm", empty


def test_comment_with_text_is_valid() -> None:
    """Заполненный комментарий ошибок не даёт."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("cm", "comment", "Пояснение"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "empty_comment_text" not in codes(errors), errors
    assert errors == [], errors


def test_empty_comment_text_only_for_comment() -> None:
    """Пустой process получает empty_node_label, а не empty_comment_text."""
    nodes = [
        node("start", "start"),
        node("p1", "process", ""),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "empty_node_label" in codes(errors), errors
    assert "empty_comment_text" not in codes(errors), errors


def test_comment_is_not_checked_for_unreachable() -> None:
    """Комментарий может быть не связан с потоком."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("cm", "comment", "Заметка"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    unreachable = [
        e for e in errors if e["code"] == "unreachable_node"
    ]
    assert unreachable == [], errors


# --- Обязательный текст соединителя ---------------------------------


def test_connector_without_text_is_reported() -> None:
    """У соединителя обязательно должно быть имя."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("c1", "connector", ""),
        node("c2", "connector", "A"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "c1"),
        edge("e3", "c1", "c2"),
        edge("e4", "c2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    empty = [
        e
        for e in errors
        if e["code"] == "empty_node_label" and e["element_id"] == "c1"
    ]
    assert empty, errors
    assert "соединитель" in empty[0]["message"], empty[0]


def test_connector_with_spaces_only_text_is_reported() -> None:
    """Подпись из пробелов считается пустой."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("c1", "connector", "   "),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "c1"),
        edge("e3", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    empty = [
        e
        for e in errors
        if e["code"] == "empty_node_label" and e["element_id"] == "c1"
    ]
    assert empty, errors


# --- Прямая связь парных соединителей --------------------------------


def test_connector_pair_linked_directly_is_reported() -> None:
    """Стрелка между парными соединителями недопустима."""
    nodes = [
        node("start", "start"),
        node("c1", "connector", "d"),
        node("c2", "connector", "d"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c1", "c2"),
        edge("e3", "c2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    linked = [e for e in errors if e["code"] == "connector_pair_linked"]
    assert linked, errors
    assert linked[0]["element_id"] in {"c1", "c2"}, linked
    assert "не могут быть соединены" in linked[0]["message"], linked[0]


def test_connector_pair_linked_ignores_case() -> None:
    """«D» и « d » — та же пара, прямая связь запрещена."""
    nodes = [
        node("start", "start"),
        node("c1", "connector", "D"),
        node("c2", "connector", " d "),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c1", "c2"),
        edge("e3", "c2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "connector_pair_linked" in codes(errors), errors


def test_connector_pair_linked_reported_once_per_pair() -> None:
    """Одна пара даёт одну ошибку, даже если стрелок две."""
    nodes = [
        node("start", "start"),
        node("c1", "connector", "d"),
        node("c2", "connector", "d"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c1", "c2"),
        edge("e3", "c2", "c1"),
        edge("e4", "c2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    linked = [e for e in errors if e["code"] == "connector_pair_linked"]
    assert len(linked) == 1, errors


def test_connectors_with_different_names_can_be_linked() -> None:
    """Разные имена — обычная связь разрешена."""
    nodes = [
        node("start", "start"),
        node("c1", "connector", "A"),
        node("c2", "connector", "B"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c1", "c2"),
        edge("e3", "c2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "connector_pair_linked" not in codes(errors), errors


# --- Бесконечный цикл через соединители ------------------------------


def loop_schema(with_exit: bool = False) -> tuple[list, list]:
    """Петля d1 -> вторая часть -> b1 -> d1 без выхода к «Концу»."""
    if not with_exit:
        nodes = [
            node("start", "start"),
            node("p1", "process"),
            node("d1", "connector", "d"),
            node("d2", "connector", "d"),
            node("p2", "process"),
            node("b1", "connector", "b"),
            node("b2", "connector", "b"),
            node("end1", "end"),
        ]
        edges = [
            edge("e1", "start", "p1"),
            edge("e2", "p1", "d1"),
            edge("e3", "d2", "p2"),
            edge("e4", "p2", "b1"),
            edge("e5", "b2", "d1"),
        ]
        return nodes, edges

    # Выход из петли — ветвь решения, иначе у процесса было бы два выхода.
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("d1", "connector", "d"),
        node("d2", "connector", "d"),
        node("p2", "decision"),
        node("b1", "connector", "b"),
        node("b2", "connector", "b"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "d1"),
        edge("e3", "d2", "p2"),
        edge("e4", "p2", "b1", "да"),
        edge("e5", "b2", "d1"),
        edge("e6", "p2", "end1", "нет"),
    ]
    return nodes, edges


def test_infinite_connector_loop_is_reported() -> None:
    """Замкнутый через соединители путь — отдельная понятная ошибка."""
    nodes, edges = loop_schema()

    errors = validate_schema(nodes, edges)

    loop = [e for e in errors if e["code"] == "infinite_connector_loop"]
    assert loop, errors
    assert "бесконечный цикл" in loop[0]["message"], loop[0]
    assert "не достигая блока «Конец»" in loop[0]["message"], loop[0]


def test_infinite_connector_loop_points_to_connector() -> None:
    """Ошибка указывает на соединитель в петле."""
    nodes, edges = loop_schema()

    errors = validate_schema(nodes, edges)

    loop = [e for e in errors if e["code"] == "infinite_connector_loop"]
    assert loop, errors
    assert loop[0]["element_id"] in {"d1", "b1"}, loop


def test_connector_loop_with_exit_is_not_reported() -> None:
    """Если из петли есть выход к «Концу», ошибки нет."""
    nodes, edges = loop_schema(with_exit=True)

    errors = validate_schema(nodes, edges)

    assert "infinite_connector_loop" not in codes(errors), errors
    assert errors == [], f"схема с выходом корректна: {errors}"


def test_plain_island_is_not_infinite_connector_loop() -> None:
    """Обычный недостижимый блок — не бесконечный цикл."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("island", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "island", "island"),
    ]

    errors = validate_schema(nodes, edges)

    assert "infinite_connector_loop" not in codes(errors), errors


def test_connector_loop_does_not_break_incoming_counts() -> None:
    """Петля через соединители не даёт ложных «нет входящих связей»."""
    nodes, edges = loop_schema()

    errors = validate_schema(nodes, edges)

    degree = [
        e
        for e in errors
        if e["code"] == "node_degree" and e["element_id"] == "p2"
    ]
    assert degree == [], errors


# --- Комментарий как свойство блока ---------------------------------


def test_comment_anywhere_is_ignored() -> None:
    """Комментарий не проверяется на расположение: он всегда привязан."""
    nodes, edges = placeable_schema()
    nodes.append(placed("cm", "comment", "Пояснение", 900, 700))

    errors = validate_schema(nodes, edges)

    assert "comment_unattached" not in codes(errors), errors
    assert errors == [], f"комментарий не должен давать ошибок: {errors}"


def test_comment_has_no_degree_checks() -> None:
    """Комментарий не проверяется на входы и выходы."""
    nodes, edges = placeable_schema()
    nodes.append(placed("cm", "comment", "Пояснение", 170, 200))

    errors = validate_schema(nodes, edges)

    degree = [
        e
        for e in errors
        if e["code"] == "node_degree" and e["element_id"] == "cm"
    ]
    assert degree == [], errors


def test_comment_without_coordinates_is_ignored() -> None:
    """Комментарий без координат тоже не даёт ошибок."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("cm", "comment", "Пояснение"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "comment_unattached" not in codes(errors), errors
    assert errors == [], errors


def test_two_comments_do_not_produce_errors() -> None:
    """Несколько комментариев подряд — тоже нормально."""
    nodes, edges = placeable_schema()
    nodes.append(placed("cm1", "comment", "Первый", 900, 700))
    nodes.append(placed("cm2", "comment", "Второй", 900, 770))

    errors = validate_schema(nodes, edges)

    assert errors == [], f"комментарии не влияют на проверки: {errors}"


def test_isolated_comment_without_edges_is_valid() -> None:
    """Висящий комментарий без стрелок не даёт ни одной ошибки."""
    nodes, edges = placeable_schema()
    nodes.append(placed("cm", "comment", "Пояснение", 900, 700))

    errors = validate_schema(nodes, edges)

    assert errors == [], f"висящий комментарий игнорируется: {errors}"
    assert "unreachable_node" not in codes(errors), errors
    assert "node_degree" not in codes(errors), errors
    assert "dangling_edge" not in codes(errors), errors


def test_edges_of_comment_are_ignored() -> None:
    """Даже если у комментария окажутся рёбра, они не влияют на граф."""
    nodes, edges = placeable_schema()
    nodes.append(placed("cm", "comment", "Пояснение", 900, 700))
    # Комментарий «связан» с процессом — в графе это не учитывается.
    edges.append(edge("e3", "p1", "cm"))
    edges.append(edge("e4", "cm", "end1"))

    errors = validate_schema(nodes, edges)

    assert errors == [], f"рёбра комментария игнорируются: {errors}"


def test_comment_does_not_create_cycle() -> None:
    """Петля через комментарий не считается циклом."""
    nodes, edges = placeable_schema()
    nodes.append(placed("cm", "comment", "Пояснение", 900, 700))
    edges.append(edge("e3", "cm", "cm"))

    errors = validate_schema(nodes, edges)

    cycle_errors = [
        e
        for e in errors
        if e["code"] in {"cycle_without_body", "cycles_partial_overlap"}
    ]
    assert cycle_errors == [], errors
