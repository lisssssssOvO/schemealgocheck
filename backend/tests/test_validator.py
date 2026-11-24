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


def test_branch_directly_from_decision() -> None:
    """Ветвление напрямую от блока, без служебных маркеров.

    Пользователь тянет несколько стрелок из одного блока: у decision
    это две подписанные ветви. Все узлы должны быть достижимы.
    """
    nodes = [
        node("start", "start"),
        node("a", "process"),
        node("d", "decision"),
        node("b", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "a"),
        edge("e2", "a", "d"),
        edge("e3", "d", "b", "да"),
        edge("e4", "d", "end2", "нет"),
        edge("e5", "b", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"схема с прямым ветвлением должна проходить: {errors}"


def test_decision_with_three_branches() -> None:
    """Из решения можно провести больше двух стрелок — все подписанные."""
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("end1", "end"),
        node("end2", "end"),
        node("end3", "end"),
    ]
    edges = [
        edge("e1", "start", "d"),
        edge("e2", "d", "end1", "да"),
        edge("e3", "d", "end2", "нет"),
        edge("e4", "d", "end3", "ошибка"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"три подписанные ветви корректны: {errors}"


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


def test_cycle_with_body_is_valid() -> None:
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


def test_all_data_and_loop_shapes_have_single_in_out() -> None:
    """Фигуры «Данные» и «Границы цикла» участвуют в потоке
    как «1 вход, 1 выход» (правило 5).

    Соединитель сюда не входит: в текущей версии приложения этот
    символ не используется, и правила степени к нему не применяются.
    """
    new_types = ["data", "io", "loop_start", "loop_end", "predefined"]

    for node_type in new_types:
        nodes = [
            node("start", "start"),
            node("n1", node_type),
            node("end1", "end"),
        ]
        edges = [
            edge("e1", "start", "n1"),
            edge("e2", "n1", "end1"),
        ]

        errors = validate_schema(nodes, edges)

        assert errors == [], f"тип {node_type} не должен давать ошибок: {errors}"


def test_connector_is_not_checked() -> None:
    """Соединитель не проверяется: ни степень, ни достижимость.

    Символ не используется в текущей версии приложения. Если он
    остался в старой схеме, валидатор не должен ни ругаться на
    степени входа/выхода, ни считать его «островом».
    """
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        node("c1", "connector"),  # изолированный соединитель
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"соединитель не должен давать ошибок: {errors}"
    assert "node_degree" not in codes(errors)
    assert "unreachable_node" not in codes(errors)


def test_connector_with_wrong_degree_is_ignored() -> None:
    """К соединителю не применяется правило степени входа/выхода.

    У соединителя намеренно два входа — это не должно давать ошибку
    node_degree именно для него. (Ошибки соседних блоков законны:
    у process «a» два выхода, и это настоящая ошибка схемы.)
    """
    nodes = [
        node("start", "start"),
        node("a", "process"),
        node("c1", "connector"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "a"),
        edge("e2", "a", "c1"),
        edge("e3", "a", "c1"),  # два входа в соединитель
        edge("e4", "c1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert not any(e["element_id"] == "c1" for e in degree), degree


def test_connector_in_chain_does_not_break_flow() -> None:
    """Соединитель в середине цепочки не разрывает поток.

    start -> connector -> end должен проходить: соединитель остаётся
    участником графа, иначе end стал бы недостижим.
    """
    nodes = [
        node("start", "start"),
        node("c1", "connector"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"соединитель в цепочке не должен ломать поток: {errors}"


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


def test_new_shape_without_connection_is_an_error() -> None:
    """Фигура без связей нарушает правило «1 вход, 1 выход»."""
    nodes = [
        node("start", "start"),
        node("data1", "data"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    codes_set = codes(errors)
    assert "node_degree" in codes_set, f"получено: {codes_set}"
    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "data1" for e in degree), degree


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


def positioned(node_id: str, node_type: str, x: int, y: int) -> dict:
    """Узел с координатами: нужен для проверки раскладки блоков."""
    return {
        "id": node_id,
        "type": "gost",
        "position": {"x": x, "y": y},
        "width": 150,
        "height": 60,
        "data": {"nodeType": node_type},
    }


def test_arrangement_does_not_affect_validation() -> None:
    """Координаты блоков не влияют на результат проверки.

    Геометрическая проверка edge_direction удалена: поток алгоритма
    задаётся связями, а не экранными координатами. Одна и та же
    схема должна проходить независимо от раскладки.
    """
    # Блоки сверху вниз.
    top_down = [
        positioned("start", "start", 100, 0),
        positioned("p1", "process", 100, 200),
        positioned("end1", "end", 100, 400),
    ]
    # Те же связи, но блоки «вверх ногами».
    bottom_up = [
        positioned("start", "start", 100, 400),
        positioned("p1", "process", 100, 200),
        positioned("end1", "end", 100, 0),
    ]
    # И «в линию сбоку».
    sideways = [
        positioned("start", "start", 100, 0),
        positioned("p1", "process", 500, 0),
        positioned("end1", "end", 900, 0),
    ]

    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    for name, layout in (
        ("сверху вниз", top_down),
        ("снизу вверх", bottom_up),
        ("сбоку", sideways),
    ):
        errors = validate_schema(layout, edges)
        assert errors == [], f"раскладка «{name}» не должна давать ошибок: {errors}"


def test_edge_direction_code_is_gone() -> None:
    """Кода edge_direction больше нет в списке возможных ошибок."""
    nodes = [
        positioned("start", "start", 100, 400),
        positioned("p1", "process", 100, 200),
        positioned("end1", "end", 100, 0),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "edge_direction" not in codes(errors), errors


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
