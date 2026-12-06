"""Структурные проверки схемы."""

from typing import Any

from .common import (
    COMMENT,
    CONNECTOR,
    DECISION,
    DECISION_MULTI,
    DECISION_PAIRS,
    END,
    INVALID_TERMINATOR,
    LOOP_TYPES,
    PREDEFINED,
    SINGLE_IN_SINGLE_OUT_TYPES,
    START,
    SUBROUTINE,
    TERMINATOR,
    _edge_end,
    _edge_id,
    _edge_label,
    _error,
    _node_id,
    _node_text,
    _node_type,
    _terminator_role,
)

# Типы блоков, у которых подпись обязательна.
# Границы цикла сюда не входят: у них свои поля «Имя цикла» и «Условие».
# predefined включён: отдельной проверки predefined_name_missing нет, поэтому
# пустой predefined получает ровно одну ошибку empty_node_label.
# Терминатора в наборе нет намеренно: у него node_types хранит роль
# (start/end/subroutine), а пустой терминатор ловит invalid_terminator.
LABELED_TYPES = frozenset(
    {"process", "decision", DECISION_MULTI, "data", PREDEFINED, CONNECTOR}
)

# Названия блоков для текста ошибки.
_TYPE_DISPLAY = {
    "process": "процесс",
    "decision": "решение",
    DECISION_MULTI: "множественное решение",
    "data": "данные",
    PREDEFINED: "предопределённый процесс",
    TERMINATOR: "терминатор",
    CONNECTOR: "соединитель",
}


# разбирает узлы и сразу ловит дубли id
def _parse_nodes(
    nodes: list,
    errors: list[dict[str, Any]],
) -> tuple[list[str], dict[str, str | None], list[str]]:
    node_ids: list[str] = []
    node_types: dict[str, str | None] = {}
    invalid_terminators: list[str] = []

    for node in nodes:
        node_id = _node_id(node)
        if node_id is None:
            continue

        if node_id in node_types:
            errors.append(
                _error(
                    "duplicate_id",
                    f"Идентификатор «{node_id}» встречается у нескольких "
                    "блоков: id должен быть уникальным",
                    node_id,
                )
            )
            continue

        node_ids.append(node_id)

        node_type = _node_type(node)
        if node_type == TERMINATOR:
            role = _terminator_role(node)
            if role is not None:
                node_types[node_id] = role
            elif _node_text(node):
                node_types[node_id] = SUBROUTINE
            else:
                invalid_terminators.append(node_id)
                node_types[node_id] = INVALID_TERMINATOR
        else:
            node_types[node_id] = node_type

    return node_ids, node_types, invalid_terminators


# разбирает рёбра и отбрасывает висячие
def _parse_edges(
    edges: list,
    node_types: dict[str, str | None],
    errors: list[dict[str, Any]],
) -> list[tuple[str, str, dict[str, Any]]]:
    valid_edges: list[tuple[str, str, dict[str, Any]]] = []

    for edge in edges:
        if not isinstance(edge, dict):
            errors.append(
                _error("dangling_edge", "Ребро имеет неверный формат", None)
            )
            continue

        source = _edge_end(edge, "source")
        target = _edge_end(edge, "target")
        edge_id = _edge_id(edge)

        # Связи комментария не участвуют в графе: он не блок алгоритма,
        # поэтому его рёбра не влияют на степени, достижимость и циклы.
        # Проверяем это до «висячих» рёбер: такая связь просто не считается.
        if (
            source is not None
            and node_types.get(source) == COMMENT
        ) or (
            target is not None
            and node_types.get(target) == COMMENT
        ):
            continue

        if source is None or target is None:
            errors.append(
                _error(
                    "dangling_edge",
                    "У ребра не указано начало или конец",
                    edge_id,
                )
            )
            continue

        if source not in node_types or target not in node_types:
            missing = []
            if source not in node_types:
                missing.append(f"начало «{source}»")
            if target not in node_types:
                missing.append(f"конец «{target}»")
            errors.append(
                _error(
                    "dangling_edge",
                    "Ребро ссылается на несуществующий узел: "
                    + ", ".join(missing),
                    edge_id,
                )
            )
            continue

        valid_edges.append((source, target, edge))

    return valid_edges


# проверяет, что у блоков с обязательной подписью есть текст
def _validate_node_labels(
    errors: list[dict[str, Any]],
    nodes: list,
    node_types: dict[str, str | None],
) -> None:
    for node in nodes:
        node_id = _node_id(node)
        if node_id is None or node_id not in node_types:
            continue

        node_type = node_types[node_id]

        # У комментария своя ошибка: он не блок алгоритма, а пояснение,
        # поэтому текст у него обязателен по другой причине.
        if node_type == COMMENT:
            if not _node_text(node):
                errors.append(
                    _error(
                        "empty_comment_text",
                        "Блок «Комментарий» не содержит текста. "
                        "Напишите пояснение к блоку.",
                        node_id,
                    )
                )
            continue

        if node_type not in LABELED_TYPES:
            continue

        # _node_text уже обрезает пробелы, поэтому «   » тоже пустая подпись.
        if _node_text(node):
            continue

        display = _TYPE_DISPLAY.get(node_type, node_type)
        errors.append(
            _error(
                "empty_node_label",
                f"У блока «{display}» отсутствует текст. "
                "Подпишите, что он делает.",
                node_id,
            )
        )


# проверки начала, конца, степеней и подписей
def _validate_structure(
    errors: list[dict[str, Any]],
    checked_ids: list[str],
    node_types: dict[str, str | None],
    invalid_terminators: list[str],
    incoming: dict[str, list[str]],
    outgoing: dict[str, list[str]],
    ordinary_incoming: dict[str, list[str]],
    valid_edges: list[tuple[str, str, dict[str, Any]]],
) -> tuple[list[str], list[str]]:
    starts = [nid for nid in checked_ids if node_types[nid] == START]
    ends = [nid for nid in checked_ids if node_types[nid] == END]

    for node_id in invalid_terminators:
        if node_id not in checked_ids:
            continue
        errors.append(
            _error(
                "invalid_terminator",
                "Не удалось определить роль терминатора: подпишите блок "
                "«Начало» или «Конец»",
                node_id,
            )
        )

    if not starts:
        errors.append(
            _error("start_missing", "В схеме нет блока «начало»", None)
        )
    elif len(starts) > 1:
        errors.append(
            _error(
                "start_count",
                f"Блоков «начало» должно быть ровно один, найдено {len(starts)}",
                starts[1],
            )
        )

    if not ends:
        errors.append(
            _error("end_missing", "В схеме нет блока «конец»", None)
        )

    for start in starts:
        if incoming[start]:
            errors.append(
                _error(
                    "start_has_incoming",
                    "У блока «начало» не может быть входящих связей",
                    start,
                )
            )
        if len(outgoing[start]) != 1:
            errors.append(
                _error(
                    "node_degree",
                    "У блока «начало» должно быть ровно одно исходящее ребро, "
                    f"а найдено {len(outgoing[start])}",
                    start,
                )
            )

    for end in ends:
        if outgoing[end]:
            errors.append(
                _error(
                    "end_has_outgoing",
                    "У блока «конец» не может быть исходящих связей",
                    end,
                )
            )
        if len(incoming[end]) < 1:
            errors.append(
                _error(
                    "node_degree",
                    "У блока «конец» должно быть не меньше одного "
                    "входящего ребра",
                    end,
                )
            )

    for node_id in checked_ids:
        node_type = node_types[node_id]

        # Комментарий и соединитель проверяются своими правилами.
        if node_type in {COMMENT, CONNECTOR}:
            continue

        if node_type == DECISION:
            out_ok = len(outgoing[node_id]) == 2
            out_required = "ровно две исходящие ветви"
        elif node_type == DECISION_MULTI:
            out_ok = len(outgoing[node_id]) >= 2
            out_required = "не меньше двух исходящих ветвей"
        elif node_type in SINGLE_IN_SINGLE_OUT_TYPES:
            out_ok = len(outgoing[node_id]) == 1
            out_required = "ровно одно исходящее ребро"
        elif node_type in LOOP_TYPES:
            out_ok = len(outgoing[node_id]) == 1
            out_required = "ровно одно исходящее ребро"
        else:
            continue

        in_count = len(ordinary_incoming[node_id])
        out_count = len(outgoing[node_id])

        if in_count < 1:
            errors.append(
                _error(
                    "node_degree",
                    "У блока нет входящих связей, а должно быть не меньше одного",
                    node_id,
                )
            )
            continue

        if not out_ok:
            errors.append(
                _error(
                    "node_degree",
                    f"У блока должно быть {out_required}, "
                    f"а найдено {out_count}",
                    node_id,
                )
            )

    for node_id in checked_ids:
        if node_types[node_id] not in {DECISION, DECISION_MULTI}:
            continue

        in_count = len(ordinary_incoming[node_id])

        if in_count < 1:
            errors.append(
                _error(
                    "decision_incoming",
                    "У блока «решение» должно быть не меньше одного "
                    f"входящего ребра, а найдено {in_count}",
                    node_id,
                )
            )

    # Границы подпрограммы — это терминаторы с именем. Один из пары открывает
    # тело (0 входов, 1 выход), второй закрывает (1+ входов, 0 выходов).
    # Терминатор с входами и выходами сразу роль границы не выполняет.
    for node_id in checked_ids:
        if node_types[node_id] != SUBROUTINE:
            continue

        in_count = len(incoming[node_id])
        out_count = len(outgoing[node_id])

        if in_count and out_count:
            errors.append(
                _error(
                    "node_degree",
                    "У терминатора подпрограммы есть и входящие, и исходящие "
                    "связи: граница подпрограммы либо открывает тело "
                    "(0 входов, 1 выход), либо закрывает его "
                    "(1+ входов, 0 выходов)",
                    node_id,
                )
            )
        elif not in_count and not out_count:
            errors.append(
                _error(
                    "node_degree",
                    "Терминатор подпрограммы ни с чем не соединён: "
                    "у границы подпрограммы должна быть хотя бы одна связь",
                    node_id,
                )
            )
        elif not in_count and out_count != 1:
            errors.append(
                _error(
                    "node_degree",
                    "У начала подпрограммы должно быть ровно одно исходящее "
                    f"ребро, а найдено {out_count}",
                    node_id,
                )
            )

    # Подписи ветвей. У обычного решения две ветви должны образовывать
    # логическую пару («да»/«нет», «1»/«0», ...). У множественного решения
    # подписи любые, лишь бы не повторялись.
    decision_edges: dict[str, list[dict[str, Any]]] = {}
    for source, _target, edge in valid_edges:
        if node_types[source] in {DECISION, DECISION_MULTI}:
            decision_edges.setdefault(source, []).append(edge)

    for node_id, node_edges in decision_edges.items():
        node_type = node_types[node_id]
        display = _TYPE_DISPLAY.get(node_type, node_type)

        seen_labels: set[str] = set()
        labels: list[str] = []
        duplicate = False
        missing = False

        for edge in node_edges:
            label = _edge_label(edge)
            if not label:
                missing = True
                errors.append(
                    _error(
                        "decision_label_missing",
                        f"Ветвь блока «{display}» не подписана: укажите условие "
                        "(например, «да» или «нет».)",
                        _edge_id(edge),
                    )
                )
                continue

            # «Да» и «да  » — одна и та же подпись.
            key = " ".join(label.split()).casefold()
            labels.append(key)

            if key in seen_labels and not duplicate:
                duplicate = True
                errors.append(
                    _error(
                        "duplicate_decision_label",
                        f"У блока «{display}» повторяется подпись ветви "
                        f"«{label}»: сделайте подписи разными",
                        node_id,
                    )
                )
            seen_labels.add(key)

        # Пару проверяем только когда обе ветви подписаны и подписи разные:
        # иначе пользователь получил бы две ошибки об одном и том же.
        if (
            node_type == DECISION
            and len(node_edges) == 2
            and not missing
            and not duplicate
            and frozenset(labels) not in DECISION_PAIRS
        ):
            errors.append(
                _error(
                    "invalid_decision_pair",
                    "Подписи веток у блока «Решение» должны быть логической "
                    "парой (например, «да» и «нет» или «1» и «0»).",
                    node_id,
                )
            )

    return starts, ends


# ловит переход start сразу в end
def _validate_empty_program(
    errors: list[dict[str, Any]],
    valid_edges: list[tuple[str, str, dict[str, Any]]],
    node_types: dict[str, str | None],
) -> None:
    for source, target, edge in valid_edges:
        if node_types[source] == START and node_types[target] == END:
            errors.append(
                _error(
                    "empty_program",
                    "После блока «начало» сразу идёт блок «конец»: "
                    "алгоритм пуст",
                    _edge_id(edge) or target,
                )
            )


__all__ = [
    "_parse_edges",
    "_parse_nodes",
    "_validate_empty_program",
    "_validate_node_labels",
    "_validate_structure",
]
