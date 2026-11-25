"""Проверки границ цикла (``loop_start`` / ``loop_end``).

Парность, имя, условие, вложенность, изоляция тела цикла
и пустое тело.
"""

from app.services.validator import validate_schema
from .conftest import node, edge, codes


def loop_node(node_id: str, node_type: str, name: str = "", condition: str = "") -> dict:
    """Блок границы цикла с именем и условием в data."""
    data = {"label": node_id}
    if name:
        data["loopName"] = name
    if condition:
        data["condition"] = condition
    return {"id": node_id, "type": node_type, "data": data}


def loop_schema(
    start_name: str = "loop1",
    end_name: str = "loop1",
    start_condition: str = "i < 10",
    end_condition: str = "",
    body_outside: str | None = None,
) -> tuple[list, list]:
    """Собирает схему с одним циклом: start -> ls -> body -> le -> end."""
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", start_name, start_condition),
        node("body", "process"),
        loop_node("le", "loop_end", end_name, end_condition),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]
    if body_outside:
        nodes.append(node(body_outside, "process"))
        edges.append(edge("e5", "body", body_outside))
        edges.append(edge("e6", body_outside, "end"))
        edges = [e for e in edges if e["id"] != "e4"]
    return nodes, edges


def nested_loops_schema(d_branch_to: str) -> tuple[list, list]:
    """Вложенные циклы a (внешний) и b (внутренний).

    Внутри тела b стоит решение; его ветвь «нет» ведёт к ``d_branch_to``.
    """
    nodes = [
        node("start", "start"),
        loop_node("ls_a", "loop_start", "a", "i < 10"),
        node("p1", "process"),
        loop_node("ls_b", "loop_start", "b", "j < 5"),
        node("d", "decision"),
        node("body_b", "process"),
        loop_node("le_b", "loop_end", "b"),
        node("p2", "process"),
        loop_node("le_a", "loop_end", "a"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls_a"),
        edge("e2", "ls_a", "p1"),
        edge("e3", "p1", "ls_b"),
        edge("e4", "ls_b", "d"),
        edge("e5", "d", "body_b", "да"),
        edge("e6", "body_b", "le_b"),
        edge("e7", "le_b", "p2"),
        edge("e8", "p2", "le_a"),
        edge("e9", "le_a", "end"),
        edge("e10", "d", d_branch_to, "нет"),
    ]
    return nodes, edges


def test_valid_loop_passes() -> None:
    """Корректный цикл с именем и условием проходит."""
    nodes, edges = loop_schema()

    errors = validate_schema(nodes, edges)

    assert errors == [], f"корректный цикл должен проходить: {errors}"


def test_loop_condition_on_end_is_valid() -> None:
    """Условие можно задать у loop_end вместо loop_start."""
    nodes, edges = loop_schema(start_condition="", end_condition="i < 10")

    errors = validate_schema(nodes, edges)

    assert errors == [], f"условие у конца цикла допустимо: {errors}"


def test_loop_name_missing() -> None:
    """Пустое имя у границы цикла — loop_name_mismatch."""
    nodes, edges = loop_schema(start_name="")

    errors = validate_schema(nodes, edges)

    assert "loop_name_mismatch" in codes(errors), errors
    mismatch = [e for e in errors if e["code"] == "loop_name_mismatch"]
    assert any(e["element_id"] == "ls" for e in mismatch), mismatch


def test_loop_name_mismatch() -> None:
    """Разные имена у начала и конца — loop_name_mismatch и обе unmatched."""
    nodes, edges = loop_schema(start_name="loopA", end_name="loopB")

    errors = validate_schema(nodes, edges)

    assert "loop_name_mismatch" in codes(errors), errors
    assert "unmatched_loop_start" in codes(errors), errors
    assert "unmatched_loop_end" in codes(errors), errors


def test_loop_condition_missing() -> None:
    """Нет условия ни на одной границе — loop_condition_missing."""
    nodes, edges = loop_schema(start_condition="", end_condition="")

    errors = validate_schema(nodes, edges)

    assert "loop_condition_missing" in codes(errors), errors
    condition = [e for e in errors if e["code"] == "loop_condition_missing"]
    assert condition[0]["element_id"] == "ls", condition


def test_unmatched_loop_start() -> None:
    """loop_start без парного loop_end — unmatched_loop_start."""
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "unmatched_loop_start" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "unmatched_loop_start"]
    assert unmatched[0]["element_id"] == "ls", unmatched


def test_unmatched_loop_end() -> None:
    """loop_end без парного loop_start — unmatched_loop_end."""
    nodes = [
        node("start", "start"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1", "i < 10"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "body"),
        edge("e2", "body", "le"),
        edge("e3", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "unmatched_loop_end" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "unmatched_loop_end"]
    assert unmatched[0]["element_id"] == "le", unmatched


def test_loop_boundaries_degree_is_checked() -> None:
    """У границ цикла проверяется степень: вход >= 1, выход == 1."""
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    # У loop_start два выхода — ошибка степени.
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "ls", "end"),
        edge("e4", "body", "le"),
        edge("e5", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "ls" for e in degree), degree


def test_loop_start_without_output_reports_degree() -> None:
    """У loop_start нет выхода — node_degree про исходящее ребро."""
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "start", "le"),
        edge("e3", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "ls" for e in degree), degree


def test_nested_loops_are_valid() -> None:
    """Вложенные циклы: внутренний целиком внутри внешнего."""
    nodes = [
        node("start", "start"),
        loop_node("ls1", "loop_start", "outer", "i < 10"),
        node("a", "process"),
        loop_node("ls2", "loop_start", "inner", "j < 5"),
        node("b", "process"),
        loop_node("le2", "loop_end", "inner"),
        node("c", "process"),
        loop_node("le1", "loop_end", "outer"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls1"),
        edge("e2", "ls1", "a"),
        edge("e3", "a", "ls2"),
        edge("e4", "ls2", "b"),
        edge("e5", "b", "le2"),
        edge("e6", "le2", "c"),
        edge("e7", "c", "le1"),
        edge("e8", "le1", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"вложенные циклы должны проходить: {errors}"
    assert "improper_loop_nesting" not in codes(errors)


def test_sequential_loops_are_valid() -> None:
    """Два цикла подряд, не пересекаются — корректно."""
    nodes = [
        node("start", "start"),
        loop_node("ls1", "loop_start", "first", "i < 10"),
        node("a", "process"),
        loop_node("le1", "loop_end", "first"),
        loop_node("ls2", "loop_start", "second", "j < 5"),
        node("b", "process"),
        loop_node("le2", "loop_end", "second"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls1"),
        edge("e2", "ls1", "a"),
        edge("e3", "a", "le1"),
        edge("e4", "le1", "ls2"),
        edge("e5", "ls2", "b"),
        edge("e6", "b", "le2"),
        edge("e7", "le2", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"последовательные циклы корректны: {errors}"


def test_improper_loop_nesting_is_reported() -> None:
    """Циклы пересекаются частично — improper_loop_nesting.

    Внутренний цикл начинается внутри внешнего, но его конец стоит
    уже после конца внешнего: циклы переплетены, а не вложены.
    """
    nodes = [
        node("start", "start"),
        loop_node("ls1", "loop_start", "outer", "i < 10"),
        node("a", "process"),
        loop_node("ls2", "loop_start", "inner", "j < 5"),
        node("b", "process"),
        loop_node("le1", "loop_end", "outer"),
        node("c", "process"),
        loop_node("le2", "loop_end", "inner"),
        node("end", "end"),
    ]
    # Внешний цикл закрывается (le1) раньше внутреннего (le2).
    edges = [
        edge("e1", "start", "ls1"),
        edge("e2", "ls1", "a"),
        edge("e3", "a", "ls2"),
        edge("e4", "ls2", "b"),
        edge("e5", "b", "le1"),
        edge("e6", "le1", "c"),
        edge("e7", "c", "le2"),
        edge("e8", "le2", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "improper_loop_nesting" in codes(errors), errors


def test_loop_escape_is_reported() -> None:
    """Из тела цикла есть выход наружу — loop_escape.

    Внутри цикла стоит решение: одна ветвь штатно ведёт к loop_end,
    вторая уводит из тела наружу.
    """
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("d", "decision"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("outside", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "d"),
        edge("e3", "d", "body", "да"),
        edge("e4", "body", "le"),
        # Побег: ветвь решения уходит из тела наружу.
        edge("e5", "d", "outside", "нет"),
        edge("e6", "le", "end"),
        edge("e7", "outside", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_escape" in codes(errors), errors
    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape[0]["element_id"] == "d", escape


def test_closed_loop_has_no_escape() -> None:
    """Корректный цикл: выход только через loop_end, побега нет."""
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_escape" not in codes(errors), errors
    assert errors == [], f"замкнутый цикл корректен: {errors}"


def test_loop_boundary_accepts_multiple_inputs() -> None:
    """У границы цикла может быть несколько входов (слияние веток)."""
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("p", "process"),
        node("q", "process"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "d"),
        edge("e2", "d", "p", "да"),
        edge("e3", "d", "q", "нет"),
        edge("e4", "p", "ls"),
        edge("e5", "q", "ls"),
        edge("e6", "ls", "body"),
        edge("e7", "body", "le"),
        edge("e8", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"два входа в цикл допустимы: {errors}"


def test_loop_boundary_without_input_reports_degree() -> None:
    """У границы цикла нет входов — ошибка степени."""
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "body"),
        edge("e2", "body", "le"),
        edge("e3", "le", "end"),
        edge("e4", "ls", "body"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "ls" for e in degree), errors


def test_loop_body_must_not_escape_via_decision() -> None:
    """Ветвь решения внутри цикла не может уводить из тела наружу."""
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("d", "decision"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("outside", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "d"),
        edge("e3", "d", "body", "да"),
        edge("e4", "body", "le"),
        edge("e5", "d", "outside", "нет"),
        edge("e6", "le", "end"),
        edge("e7", "outside", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_escape" in codes(errors), errors
    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape[0]["element_id"] == "d", escape


def test_loop_condition_duplicate_is_reported() -> None:
    """Условие задано и в начале, и в конце — loop_condition_duplicate."""
    nodes, edges = loop_schema(
        start_condition="i < 10",
        end_condition="i >= 10",
    )

    errors = validate_schema(nodes, edges)

    assert "loop_condition_duplicate" in codes(errors), errors
    duplicate = [e for e in errors if e["code"] == "loop_condition_duplicate"]
    assert duplicate[0]["element_id"] == "ls", duplicate
    assert "только в одном" in duplicate[0]["message"], duplicate[0]


def test_loop_condition_on_start_only_is_valid() -> None:
    """Условие только у loop_start — корректно."""
    nodes, edges = loop_schema(start_condition="i < 10", end_condition="")

    errors = validate_schema(nodes, edges)

    assert "loop_condition_duplicate" not in codes(errors), errors
    assert "loop_condition_missing" not in codes(errors), errors


def test_loop_condition_on_end_only_is_valid() -> None:
    """Условие только у loop_end — корректно."""
    nodes, edges = loop_schema(start_condition="", end_condition="i >= 10")

    errors = validate_schema(nodes, edges)

    assert "loop_condition_duplicate" not in codes(errors), errors
    assert "loop_condition_missing" not in codes(errors), errors


def test_loop_name_is_not_taken_from_label() -> None:
    """Имя ищется в data.loopName, а не в подписи блока."""
    nodes = [
        node("start", "start"),
        # Подпись содержит «loop1», но data.loopName пуст.
        {"id": "ls", "type": "loop_start", "data": {"label": "loop1", "condition": "i < 10"}},
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_name_mismatch" in codes(errors), errors


def test_loop_condition_is_not_taken_from_label() -> None:
    """Условие ищется в data.condition, а не в подписи блока."""
    nodes = [
        node("start", "start"),
        # Условие записано в label, но data.condition пуст.
        {"id": "ls", "type": "loop_start", "data": {"label": "i < 10", "loopName": "loop1"}},
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_condition_missing" in codes(errors), errors


def test_empty_loop_body_is_reported() -> None:
    """Прямая связь loop_start -> loop_end: тело цикла пустое."""
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "le"),
        edge("e3", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "empty_loop_body" in codes(errors), errors
    empty = [e for e in errors if e["code"] == "empty_loop_body"]
    assert empty[0]["element_id"] == "ls", empty
    assert "пустое" in empty[0]["message"], empty[0]
    assert "loop1" in empty[0]["message"], empty[0]


def test_loop_with_body_is_not_empty() -> None:
    """Цикл с одним блоком в теле не даёт empty_loop_body."""
    nodes, edges = loop_schema()

    errors = validate_schema(nodes, edges)

    assert "empty_loop_body" not in codes(errors), errors


def test_nested_loop_with_inner_cycle_is_not_empty() -> None:
    """Внешний цикл, содержащий только вложенный, не считается пустым."""
    nodes = [
        node("start", "start"),
        loop_node("ls1", "loop_start", "outer", "i < 10"),
        loop_node("ls2", "loop_start", "inner", "j < 5"),
        node("b", "process"),
        loop_node("le2", "loop_end", "inner"),
        loop_node("le1", "loop_end", "outer"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls1"),
        edge("e2", "ls1", "ls2"),
        edge("e3", "ls2", "b"),
        edge("e4", "b", "le2"),
        edge("e5", "le2", "le1"),
        edge("e6", "le1", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "empty_loop_body" not in codes(errors), errors


def test_loop_escape_message_has_no_node_ids() -> None:
    """Текст loop_escape не содержит технических id узлов."""
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("node_1795546651628_7", "decision"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("node_1795365826676_9", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "node_1795546651628_7"),
        edge("e3", "node_1795546651628_7", "body", "да"),
        edge("e4", "body", "le"),
        edge("e5", "node_1795546651628_7", "node_1795365826676_9", "нет"),
        edge("e6", "le", "end"),
        edge("e7", "node_1795365826676_9", "end"),
    ]

    errors = validate_schema(nodes, edges)

    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape, errors
    message = escape[0]["message"]

    # Имя цикла в тексте есть, технических id — нет.
    assert "loop1" in message, message
    assert "node_1795546651628_7" not in message, message
    assert "node_1795365826676_9" not in message, message
    assert "node_" not in message, message
    assert "перенаправьте" in message, message


def test_loop_escape_to_outer_loop_end() -> None:
    """Блок в теле b, ведущий к loop_end внешнего a — loop_escape."""
    nodes, edges = nested_loops_schema("le_a")

    errors = validate_schema(nodes, edges)

    assert "loop_escape" in codes(errors), errors
    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape[0]["element_id"] == "d", escape
    # Имя виновного цикла — внутреннего b, а не внешнего a.
    assert "«b»" in escape[0]["message"], escape[0]["message"]


def test_loop_end_of_own_loop_is_allowed() -> None:
    """Блок в теле b, ведущий к loop_end своего же b — корректно."""
    nodes, edges = nested_loops_schema("le_b")

    errors = validate_schema(nodes, edges)

    assert errors == [], f"переход к концу своего цикла допустим: {errors}"
    assert "loop_escape" not in codes(errors)


def test_loop_escape_to_neighbour_loop_end() -> None:
    """Блок из цикла a, ведущий к loop_end соседнего b — loop_escape."""
    nodes = [
        node("start", "start"),
        loop_node("ls_a", "loop_start", "a", "i < 10"),
        node("d", "decision"),
        loop_node("le_a", "loop_end", "a"),
        loop_node("ls_b", "loop_start", "b", "j < 5"),
        node("p", "process"),
        loop_node("le_b", "loop_end", "b"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls_a"),
        edge("e2", "ls_a", "d"),
        edge("e3", "d", "le_a", "да"),
        # Побег: из тела a к концу соседнего цикла b.
        edge("e4", "d", "le_b", "нет"),
        edge("e5", "le_a", "ls_b"),
        edge("e6", "ls_b", "p"),
        edge("e7", "p", "le_b"),
        edge("e8", "le_b", "end"),
    ]

    errors = validate_schema(nodes, edges)

    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape, errors
    assert escape[0]["element_id"] == "d", escape
    assert "«a»" in escape[0]["message"], escape[0]["message"]
