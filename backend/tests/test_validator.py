"""Тесты валидатора схем по ГОСТ 19.701-90."""

from app.services.validator import validate_schema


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

    # Нехватка выходов у решения теперь приходит кодом node_degree:
    # степень проверяется общим правилом, текст касается выходов.
    degree_errors = [e for e in errors if e["code"] == "node_degree"]
    assert len(degree_errors) == 1, errors
    assert degree_errors[0]["element_id"] == "d1", degree_errors
    assert "исходящих" in degree_errors[0]["message"], degree_errors[0]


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


def test_all_linear_shapes_have_single_in_out() -> None:
    """Фигуры «Данные», «Предопределённый процесс», ввод-вывод
    участвуют в потоке как «1 вход, 1 выход».

    Границы цикла (loop_start / loop_end) сюда не входят: у них свои
    проверки парности и изоляции, а степень проверяется отдельно.
    Соединитель тоже не проверяется — символ не используется.
    """
    new_types = ["data", "io"]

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


def test_predefined_with_existing_subprogram_is_valid() -> None:
    """Предопределённый процесс со ссылкой на существующую подпрограмму."""
    nodes = [
        node("start", "start"),
        node("n1", "predefined", "sort"),
        node("end1", "end"),
        terminator("sub_in", "sort"),
        node("sub_body", "process"),
        terminator("sub_out", "sort"),
    ]
    edges = [
        edge("e1", "start", "n1"),
        edge("e2", "n1", "end1"),
        edge("e3", "sub_in", "sub_body"),
        edge("e4", "sub_body", "sub_out"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"predefined со своей подпрограммой: {errors}"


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


# --- Сходящиеся ветви (ГОСТ 4.2.3) ---------------------------------


def test_merging_branches_into_process_is_valid() -> None:
    """Две ветви сходятся в один блок «процесс» — это корректно.

    По ГОСТ 4.2.3 ветви могут сходиться, поэтому у линейного блока
    допускается несколько входов. Выход по-прежнему один.
    """
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("a", "process"),
        node("b", "process"),
        node("merge", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "d"),
        edge("e2", "d", "a", "да"),
        edge("e3", "d", "b", "нет"),
        # Обе ветви приходят в один блок.
        edge("e4", "a", "merge"),
        edge("e5", "b", "merge"),
        edge("e6", "merge", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"сходящиеся ветви допустимы: {errors}"
    assert "node_degree" not in codes(errors)


def test_merging_branches_into_decision_is_valid() -> None:
    """К блоку «решение» может вести несколько стрелок."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("a", "process"),
        node("b", "process"),
        node("d2", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "a", "да"),
        edge("e3", "d1", "b", "нет"),
        edge("e4", "a", "d2"),
        edge("e5", "b", "d2"),  # второй вход в решение
        edge("e6", "d2", "end1", "да"),
        edge("e7", "d2", "end2", "нет"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"слияние веток в решение допустимо: {errors}"
    assert "decision_incoming" not in codes(errors)


def test_process_without_input_is_still_an_error() -> None:
    """Отсутствие входа по-прежнему ошибка: правило требует >= 1."""
    nodes = [
        node("start", "start"),
        node("orphan", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "end"),
        edge("e2", "orphan", "end"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "orphan" for e in degree), errors


def test_process_with_two_outputs_is_still_an_error() -> None:
    """Два выхода у линейного блока — ошибка (выход всегда один)."""
    nodes = [
        node("start", "start"),
        node("p", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "p"),
        edge("e2", "p", "end1"),
        edge("e3", "p", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "p" for e in degree), errors


# --- Дубликаты id ---------------------------------------------------


def test_duplicate_id_is_reported() -> None:
    """Два узла с одинаковым id — ошибка duplicate_id."""
    nodes = [
        node("start", "start"),
        node("dup", "process"),
        node("dup", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "dup"),
        edge("e2", "dup", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "duplicate_id" in codes(errors), errors
    duplicate = [e for e in errors if e["code"] == "duplicate_id"]
    assert duplicate[0]["element_id"] == "dup", duplicate


def test_duplicate_id_is_reported_once_per_repeat() -> None:
    """Три узла с одним id дают две ошибки — по одной на повтор."""
    nodes = [
        node("start", "start"),
        node("x", "process"),
        node("x", "process"),
        node("x", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "x"),
        edge("e2", "x", "end"),
    ]

    errors = validate_schema(nodes, edges)

    duplicates = [e for e in errors if e["code"] == "duplicate_id"]
    assert len(duplicates) == 2, duplicates


def test_unique_ids_do_not_trigger_duplicate() -> None:
    """Корректная схема не даёт duplicate_id."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "duplicate_id" not in codes(errors), errors


# --- Терминаторы ----------------------------------------------------


def test_terminator_roles_by_text() -> None:
    """Терминаторы «Начало» и «Конец» распознаются по надписи."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"терминаторы по тексту должны работать: {errors}"


def test_terminator_role_is_case_insensitive() -> None:
    """Регистр надписи не важен: «НАЧАЛО», «конец», «START», «end»."""
    variants = [
        ("НАЧАЛО", "КОНЕЦ"),
        ("начало", "конец"),
        ("Start", "End"),
        ("start", "end"),
    ]

    for start_text, end_text in variants:
        nodes = [
            terminator("t1", start_text),
            node("p1", "process"),
            terminator("t2", end_text),
        ]
        edges = [
            edge("e1", "t1", "p1"),
            edge("e2", "p1", "t2"),
        ]

        errors = validate_schema(nodes, edges)

        assert errors == [], f"вариант «{start_text}/{end_text}»: {errors}"


def test_terminator_without_role_becomes_subprogram_bound() -> None:
    """Терминатор с именем подпрограммы — её граница, а не ошибка роли.

    «Финиш» не похоже на «Начало»/«Конец», значит это имя подпрограммы.
    Пара отсутствует, поэтому ошибка — subprogram_unmatched, а не
    invalid_terminator.
    """
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Финиш"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_terminator" not in codes(errors), errors
    assert "subprogram_unmatched" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "subprogram_unmatched"]
    assert unmatched[0]["element_id"] == "t2", unmatched
    assert "Финиш" in unmatched[0]["message"], unmatched


def test_terminator_without_text_is_invalid() -> None:
    """Терминатор вовсе без текста тоже не даёт определить роль."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        {"id": "t2", "type": "terminator", "data": {}},
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_terminator" in codes(errors), errors


def test_terminator_uses_data_text_field() -> None:
    """Роль читается и из data.text, если data.label пуст."""
    nodes = [
        {"id": "t1", "type": "terminator", "data": {"text": "Начало"}},
        node("p1", "process"),
        {"id": "t2", "type": "terminator", "data": {"text": "Конец"}},
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"data.text должен работать: {errors}"


def test_terminator_start_with_incoming_is_an_error() -> None:
    """У «Начала», распознанного по тексту, не может быть входа."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
        edge("e3", "p1", "t1"),  # вход в начало
    ]

    errors = validate_schema(nodes, edges)

    assert "start_has_incoming" in codes(errors), errors
    incoming = [e for e in errors if e["code"] == "start_has_incoming"]
    assert incoming[0]["element_id"] == "t1", incoming


def test_terminator_end_with_outgoing_is_an_error() -> None:
    """У «Конца», распознанного по тексту, не может быть выхода."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Конец"),
        terminator("t3", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
        edge("e3", "t2", "t3"),  # выход из конца
    ]

    errors = validate_schema(nodes, edges)

    assert "end_has_outgoing" in codes(errors), errors
    outgoing = [e for e in errors if e["code"] == "end_has_outgoing"]
    assert outgoing[0]["element_id"] == "t2", outgoing


def test_two_terminator_starts_trigger_start_count() -> None:
    """Два терминатора «Начало» — ошибка start_count."""
    nodes = [
        terminator("t1", "Начало"),
        terminator("t2", "Начало"),
        node("p1", "process"),
        terminator("t3", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t3"),
    ]

    errors = validate_schema(nodes, edges)

    assert "start_count" in codes(errors), errors
    counted = [e for e in errors if e["code"] == "start_count"]
    assert counted[0]["element_id"] == "t2", counted


def test_terminator_only_end_triggers_start_missing() -> None:
    """Если есть только «Конец», выводится start_missing."""
    nodes = [
        node("p1", "process"),
        terminator("t2", "Конец"),
    ]
    edges = [
        edge("e1", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert "start_missing" in codes(errors), errors


def test_legacy_start_type_still_works() -> None:
    """Старый формат с явным типом start/end не сломался."""
    nodes = [
        node("s", "start"),
        node("p1", "process"),
        node("e", "end"),
    ]
    edges = [
        edge("e1", "s", "p1"),
        edge("e2", "p1", "e"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"старые типы должны работать: {errors}"


# --- Границы цикла: парность, имя, условие -------------------------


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


# --- Границы цикла: степень ---------------------------------------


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


# --- Уточнённая проверка node_degree (выходы) ----------------------


def test_decision_with_one_output_reports_node_degree() -> None:
    """У решения один выход — ошибка node_degree про выходы."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert len(degree) == 1, errors
    assert degree[0]["element_id"] == "d1"
    assert "исходящ" in degree[0]["message"], degree[0]["message"]


def test_decision_with_three_outputs_is_valid() -> None:
    """Три подписанные ветви у решения — корректно."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
        node("end3", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2", "нет"),
        edge("e4", "d1", "end3", "иначе"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"три ветви допустимы: {errors}"


def test_node_degree_message_mentions_outputs_only() -> None:
    """Текст node_degree касается только выходов."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "p1", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert degree, errors
    message = degree[0]["message"]
    assert "исходящ" in message, message
    # Про количество входов текст больше не говорит.
    assert "и 1" not in message, message


def test_missing_input_reports_node_degree() -> None:
    """Блок без входов по-прежнему ошибка."""
    nodes = [
        node("start", "start"),
        node("orphan", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "end1"),
        edge("e2", "orphan", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "orphan" for e in degree), errors


# --- Терминатор как общий тип из панели инструментов ---------------


def test_empty_terminator_is_invalid() -> None:
    """Пустой терминнатор (добавлен из панели) — invalid_terminator."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        {"id": "t2", "type": "terminator", "data": {"nodeType": "terminator", "label": ""}},
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_terminator" in codes(errors), errors
    invalid = [e for e in errors if e["code"] == "invalid_terminator"]
    assert invalid[0]["element_id"] == "t2", invalid


def test_terminator_with_nodeType_field() -> None:
    """Формат фронтенда: тип в data.nodeType, а не в корне."""
    nodes = [
        {"id": "t1", "type": "terminator", "data": {"nodeType": "terminator", "label": "Начало"}},
        node("p1", "process"),
        {"id": "t2", "type": "terminator", "data": {"nodeType": "terminator", "label": "Конец"}},
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"формат фронтенда должен работать: {errors}"


# --- Границы цикла: вложенность и изоляция -------------------------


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


# --- Тело цикла и читаемость ошибок --------------------------------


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


# --- Изоляция цикла: граница только своего цикла -------------------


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


# --- Предопределённый процесс и подпрограммы ------------------------


def subprogram_nodes(body: bool = True) -> tuple[list, list]:
    """Подпрограмма «sort»: две границы и (опционально) тело между ними."""
    nodes = [
        terminator("sub_in", "sort"),
    ]
    edges: list = []
    if body:
        nodes.append(node("sub_body", "process"))
        edges.append(edge("se1", "sub_in", "sub_body"))
        nodes.append(terminator("sub_out", "sort"))
        edges.append(edge("se2", "sub_body", "sub_out"))
    else:
        nodes.append(terminator("sub_out", "sort"))
        edges.append(edge("se1", "sub_in", "sub_out"))
    return nodes, edges


def main_schema_with_predefined(ref: str = "sort") -> tuple[list, list]:
    """Основная схема: начало -> predefined -> блок -> конец."""
    nodes = [
        node("start", "start"),
        node("call", "predefined", ref),
        node("after", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("me1", "start", "call"),
        edge("me2", "call", "after"),
        edge("me3", "after", "end"),
    ]
    return nodes, edges


def test_predefined_unmatched_is_reported() -> None:
    """predefined с именем, но без подпрограммы на холсте."""
    nodes, edges = main_schema_with_predefined("sort")

    errors = validate_schema(nodes, edges)

    assert "predefined_unmatched" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "predefined_unmatched"]
    assert unmatched[0]["element_id"] == "call", unmatched
    assert "sort" in unmatched[0]["message"], unmatched


def test_predefined_without_name_is_not_checked() -> None:
    """Блок predefined без имени не ссылается ни на что — ошибки нет."""
    nodes, edges = main_schema_with_predefined("")

    errors = validate_schema(nodes, edges)

    assert "predefined_unmatched" not in codes(errors), errors


def test_predefined_unmatched_ignores_case_and_spaces() -> None:
    """Регистр и лишние пробелы не мешают найти подпрограмму."""
    nodes, edges = main_schema_with_predefined("  SORT ")
    sub_nodes, sub_edges = subprogram_nodes()

    errors = validate_schema(nodes + sub_nodes, edges + sub_edges)

    assert "predefined_unmatched" not in codes(errors), errors


def test_subprogram_unmatched_is_reported() -> None:
    """Одна граница подпрограммы без парной — subprogram_unmatched."""
    nodes = [terminator("sub_in", "sort")]

    errors = validate_schema(nodes, [])

    assert "subprogram_unmatched" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "subprogram_unmatched"]
    assert unmatched[0]["element_id"] == "sub_in", unmatched
    assert "sort" in unmatched[0]["message"], unmatched


def test_subprogram_duplicate_is_reported() -> None:
    """Три терминатора с одним именем — подпрограмма объявлена дважды."""
    nodes = [
        terminator("sub_a", "sort"),
        terminator("sub_b", "sort"),
        terminator("sub_c", "sort"),
    ]
    edges = [
        edge("se1", "sub_a", "sub_b"),
        edge("se2", "sub_b", "sub_c"),
    ]

    errors = validate_schema(nodes, edges)

    assert "subprogram_duplicate" in codes(errors), errors
    duplicate = [e for e in errors if e["code"] == "subprogram_duplicate"]
    assert duplicate[0]["element_id"] == "sub_a", duplicate
    assert "sort" in duplicate[0]["message"], duplicate


def test_subprogram_body_empty_is_reported() -> None:
    """Прямая связь между границами — пустое тело подпрограммы."""
    nodes, edges = subprogram_nodes(body=False)

    errors = validate_schema(nodes, edges)

    assert "subprogram_body_empty" in codes(errors), errors
    empty = [e for e in errors if e["code"] == "subprogram_body_empty"]
    assert "sort" in empty[0]["message"], empty
    assert "пустое" in empty[0]["message"], empty
    assert empty[0]["element_id"] == "sub_in", empty


def test_subprogram_with_body_is_valid() -> None:
    """Корректная подпрограмма с телом не даёт ошибок."""
    main_nodes, main_edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()

    errors = validate_schema(main_nodes + sub_nodes, main_edges + sub_edges)

    assert errors == [], f"подпрограмма корректна: {errors}"


def test_subprogram_escape_is_reported() -> None:
    """Блок из тела подпрограммы ведёт наружу — subprogram_escape."""
    main_nodes, main_edges = main_schema_with_predefined("sort")
    nodes, edges = subprogram_nodes()
    # Побег: из тела подпрограммы в блок основной схемы.
    edges.append(edge("se3", "sub_body", "after"))

    errors = validate_schema(main_nodes + nodes, main_edges + edges)

    escape = [e for e in errors if e["code"] == "subprogram_escape"]
    assert escape, errors
    assert escape[0]["element_id"] == "sub_body", escape
    assert "sort" in escape[0]["message"], escape
    assert "наружу" in escape[0]["message"], escape


def test_subprogram_escape_to_other_subprogram_is_reported() -> None:
    """Переход из тела одной подпрограммы в тело другой — тоже побег."""
    nodes, edges = subprogram_nodes()
    nodes += [
        terminator("other_in", "other"),
        node("other_body", "process"),
        terminator("other_out", "other"),
    ]
    edges += [
        edge("oe1", "other_in", "other_body"),
        edge("oe2", "other_body", "other_out"),
        edge("se3", "sub_body", "other_body"),
    ]

    errors = validate_schema(nodes, edges)

    escape = [e for e in errors if e["code"] == "subprogram_escape"]
    assert escape, errors
    assert escape[0]["element_id"] == "sub_body", escape
    assert "sort" in escape[0]["message"], escape


def test_subprogram_escape_message_has_no_node_ids() -> None:
    """В тексте ошибки побега — имя подпрограммы, без технических id."""
    # Блок-получатель побега носит техническое имя; в текст оно попасть
    # не должно.
    main_nodes = [
        node("start", "start"),
        node("call", "predefined", "sort"),
        node("node_1795546651628_7", "process"),
        node("end", "end"),
    ]
    main_edges = [
        edge("me1", "start", "call"),
        edge("me2", "call", "node_1795546651628_7"),
        edge("me3", "node_1795546651628_7", "end"),
    ]
    nodes, edges = subprogram_nodes()
    edges.append(edge("se3", "sub_body", "node_1795546651628_7"))

    errors = validate_schema(main_nodes + nodes, main_edges + edges)

    escape = [e for e in errors if e["code"] == "subprogram_escape"]
    assert escape, errors
    message = escape[0]["message"]
    assert "node_" not in message, message
    assert "sort" in message, message


def test_predefined_requires_single_output() -> None:
    """У predefined выходов ровно один, как у линейного блока."""
    nodes, edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()
    nodes.append(node("extra", "process"))
    # Второй выход из predefined.
    edges.append(edge("me3", "call", "extra"))

    errors = validate_schema(nodes + sub_nodes, edges + sub_edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "call" for e in degree), errors


def test_predefined_requires_incoming() -> None:
    """У predefined должен быть хотя бы один вход."""
    nodes, edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()
    # Разрываем вход: start -> end напрямую, predefined висит сбоку.
    edges = [edge("me1", "start", "end"), edge("me2", "call", "end")]

    errors = validate_schema(nodes + sub_nodes, edges + sub_edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "call" for e in degree), errors


def test_subprogram_nodes_are_not_unreachable() -> None:
    """Узлы подпрограммы не обязаны быть достижимы из «Начала»."""
    nodes, edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()

    errors = validate_schema(nodes + sub_nodes, edges + sub_edges)

    unreachable = [e for e in errors if e["code"] == "unreachable_node"]
    assert unreachable == [], errors


def test_declared_only_subprogram_is_not_unreachable() -> None:
    """Подпрограмма без вызова: её блоки не считаются «островами»."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end", "end"),
        terminator("sub_in", "sort"),
        node("sub_b1", "process"),
        node("sub_b2", "process"),
        terminator("sub_out", "sort"),
    ]
    edges = [
        edge("m1", "start", "p1"),
        edge("m2", "p1", "end"),
        edge("s1", "sub_in", "sub_b1"),
        edge("s2", "sub_b1", "sub_b2"),
        edge("s3", "sub_b2", "sub_out"),
    ]

    errors = validate_schema(nodes, edges)

    unreachable = [e for e in errors if e["code"] == "unreachable_node"]
    assert unreachable == [], errors


def test_start_end_terminators_are_not_subprograms() -> None:
    """«Начало» и «Конец» не считаются границами подпрограмм."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], errors
    assert "subprogram_unmatched" not in codes(errors)
    assert "subprogram_duplicate" not in codes(errors)
