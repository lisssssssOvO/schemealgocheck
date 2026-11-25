"""Структурные проверки схемы.

Здесь живут разбор узлов и рёбер (включая ``duplicate_id`` и
``dangling_edge``), проверки блоков «начало»/«конец», степени участия
в потоке, входов блока «решение», подписей его ветвей и пустой
программы.

Функции получают уже подготовленные структуры графа и только
дописывают ошибки в общий список — порядок ошибок сохраняется.
"""

from typing import Any

from .common import (
    DECISION,
    END,
    INVALID_TERMINATOR,
    LOOP_TYPES,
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


def _parse_nodes(
    nodes: list,
    errors: list[dict[str, Any]],
) -> tuple[list[str], dict[str, str | None], list[str]]:
    """Разбирает узлы: id, тип и роль терминатора.

    Дубликат id сразу становится ошибкой ``duplicate_id``: раньше такой
    узел молча отбрасывался, и часть графа просто исчезала из проверок.

    Возвращает список id, карту типов и список терминаторов, у которых
    роль по тексту определить не удалось.
    """
    node_ids: list[str] = []
    node_types: dict[str, str | None] = {}
    # Терминаторы, у которых роль по тексту определить не удалось.
    invalid_terminators: list[str] = []

    for node in nodes:
        node_id = _node_id(node)
        if node_id is None:
            continue

        # Дубликат id — ошибка схемы.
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
        # Блоки «начало» и «конец» приходят как один тип terminator:
        # роль уточняется по надписи внутри блока. Любая другая
        # надпись — имя подпрограммы, её граница.
        if node_type == TERMINATOR:
            role = _terminator_role(node)
            if role is not None:
                node_types[node_id] = role
            elif _node_text(node):
                node_types[node_id] = SUBROUTINE
            else:
                # Пустая надпись: ни роль, ни имя подпрограммы
                # определить нельзя.
                invalid_terminators.append(node_id)
                node_types[node_id] = INVALID_TERMINATOR
        else:
            node_types[node_id] = node_type

    return node_ids, node_types, invalid_terminators


def _parse_edges(
    edges: list,
    node_types: dict[str, str | None],
    annotation_ids: set[str],
    errors: list[dict[str, Any]],
) -> list[tuple[str, str, dict[str, Any]]]:
    """Разбирает рёбра и отбрасывает некорректные (``dangling_edge``).

    Ребро, касающееся комментария, в граф не входит: аннотация
    не создаёт потока управления.
    """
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

        # Ребро, касающееся комментария, в граф не входит: аннотация
        # не создаёт потока управления.
        if source in annotation_ids or target in annotation_ids:
            continue

        valid_edges.append((source, target, edge))

    return valid_edges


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
    """Структурные проверки блоков и связей.

    Покрывает: единственность «Начала», наличие «Конца», отсутствие
    входов у начала и выходов у конца, степень участия в потоке
    (``node_degree``), вход блока «решение» и подписи его ветвей.

    Возвращает списки id начальных и конечных блоков — они нужны
    проверкам связности.
    """
    # --- Проверка 1: ровно один start ---------------------------------
    starts = [nid for nid in checked_ids if node_types[nid] == START]
    ends = [nid for nid in checked_ids if node_types[nid] == END]

    # Некорректный терминатор: тип terminator, но надпись не сообщает,
    # начало это или конец. Без этого блок не попал бы ни в starts,
    # ни в ends, и схема получила бы невнятное «нет блока начало».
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

    # --- Проверка 2: хотя бы один end ---------------------------------
    if not ends:
        errors.append(
            _error("end_missing", "В схеме нет блока «конец»", None)
        )

    # --- Проверка 3: у start нет входящих рёбер -----------------------
    for start in starts:
        if incoming[start]:
            errors.append(
                _error(
                    "start_has_incoming",
                    "У блока «начало» не может быть входящих связей",
                    start,
                )
            )

    # --- Проверка 4: у end нет исходящих рёбер ------------------------
    for end in ends:
        if outgoing[end]:
            errors.append(
                _error(
                    "end_has_outgoing",
                    "У блока «конец» не может быть исходящих связей",
                    end,
                )
            )

    # --- Проверка 5: степень участия в потоке -------------------------
    # По ГОСТ 4.2.3 ветви могут сходиться, поэтому входов может быть
    # несколько. Значит, типичная ошибка — неправильное число ВЫХОДОВ,
    # и тексты ниже сформулированы именно про них.
    #
    # Требования к выходам:
    # * decision — минимум две ветви;
    # * линейные блоки — ровно один выход.
    #
    # Вход считается без обратных дуг (см. ordinary_incoming).
    for node_id in checked_ids:
        node_type = node_types[node_id]

        if node_type == DECISION:
            out_ok = len(outgoing[node_id]) >= 2
            out_required = "не меньше двух исходящих ветвей"
        elif node_type in SINGLE_IN_SINGLE_OUT_TYPES:
            out_ok = len(outgoing[node_id]) == 1
            out_required = "ровно одно исходящее ребро"
        else:
            continue

        in_count = len(ordinary_incoming[node_id])
        out_count = len(outgoing[node_id])

        # Входов не может быть ноль: блок выпал бы из потока.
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

    # --- Проверка 6: вход блока «решение» -----------------------------
    # К «решению» тоже может вести несколько стрелок: ветви сходятся.
    for node_id in checked_ids:
        if node_types[node_id] != DECISION:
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

    # --- Проверка 6б: степень границ цикла ----------------------------
    # У loop_start и loop_end входов может быть несколько (ветви
    # сходятся), но выход всегда один.
    for node_id in checked_ids:
        if node_types[node_id] not in LOOP_TYPES:
            continue

        in_count = len(ordinary_incoming[node_id])
        out_count = len(outgoing[node_id])

        if in_count < 1:
            errors.append(
                _error(
                    "node_degree",
                    "У границы цикла нет входящих связей, "
                    "а должно быть не меньше одного",
                    node_id,
                )
            )
        if out_count != 1:
            errors.append(
                _error(
                    "node_degree",
                    "У границы цикла должно быть ровно одно исходящее ребро, "
                    f"а найдено {out_count}",
                    node_id,
                )
            )

    # --- Проверка 7: подписи на выходах decision ----------------------
    for source, target, edge in valid_edges:
        if node_types[source] != DECISION:
            continue
        if not _edge_label(edge):
            errors.append(
                _error(
                    "decision_label_missing",
                    "Ветвь блока «решение» не подписана: укажите условие "
                    "(например, «да» или «нет»)",
                    _edge_id(edge),
                )
            )

    return starts, ends


def _validate_empty_program(
    errors: list[dict[str, Any]],
    valid_edges: list[tuple[str, str, dict[str, Any]]],
    node_types: dict[str, str | None],
) -> None:
    """Проверка 11: после start не может сразу идти end."""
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
    "_validate_structure",
]
