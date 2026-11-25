"""Проверки границ цикла (loop_start / loop_end) и их хелперы."""

from typing import Any

from .common import (
    LOOP_END,
    LOOP_START,
    _error,
    _node_data_str,
)
from .graph_utils import _reachable_set, _reverse_graph


# имя цикла из data
def _loop_name(node: Any) -> str:
    return _node_data_str(node, "loopName")


# условие цикла из data
def _loop_condition(node: Any) -> str:
    return _node_data_str(node, "condition")


# узлы между началом и концом цикла
def _loop_bodies(
    loop_starts: list[str],
    loop_ends: list[str],
    adjacency: dict[str, list[str]],
    start_to_end: dict[str, str],
) -> dict[str, set[str]]:
    reverse = _reverse_graph(adjacency)

    bodies: dict[str, set[str]] = {}

    for start in loop_starts:
        end = start_to_end.get(start)

        from_start = _reachable_set([start], adjacency)
        if end is None:
            bodies[start] = from_start
            continue

        to_end = _reachable_set([end], reverse)
        body = from_start & to_end
        body.discard(end)
        bodies[start] = body

    return bodies


# связывает начало и конец по имени
def _loop_pairs(
    loop_starts: list[str],
    loop_ends: list[str],
    loop_names: dict[str, str],
    adjacency: dict[str, list[str]],
) -> tuple[dict[str, str], dict[str, str]]:
    start_to_end: dict[str, str] = {}
    end_to_start: dict[str, str] = {}

    ends_by_name: dict[str, list[str]] = {}
    for end in loop_ends:
        name = loop_names.get(end, "")
        if name:
            ends_by_name.setdefault(name, []).append(end)

    for start in loop_starts:
        name = loop_names.get(start, "")
        if not name:
            continue
        candidates = ends_by_name.get(name, [])
        for end in candidates:
            if end in end_to_start:
                continue
            start_to_end[start] = end
            end_to_start[end] = start
            break

    return start_to_end, end_to_start


# все проверки циклов
def _validate_loops(
    errors: list[dict[str, Any]],
    checked_ids: list[str],
    node_types: dict[str, str | None],
    loop_names: dict[str, str],
    loop_conditions: dict[str, str],
    adjacency: dict[str, list[str]],
    outgoing: dict[str, list[str]],
    raw_edges: list[tuple[str, str, dict[str, Any]]],
) -> None:
    loop_starts = [
        nid for nid in checked_ids if node_types[nid] == LOOP_START
    ]
    loop_ends = [nid for nid in checked_ids if node_types[nid] == LOOP_END]

    if not loop_starts and not loop_ends:
        return

    for node_id in loop_starts + loop_ends:
        if not loop_names.get(node_id):
            errors.append(
                _error(
                    "loop_name_mismatch",
                    "У границы цикла не указано имя: заполните поле "
                    "«Имя цикла», чтобы связать начало и конец",
                    node_id,
                )
            )

    start_to_end, end_to_start = _loop_pairs(
        loop_starts, loop_ends, loop_names, adjacency
    )

    for start, end in start_to_end.items():
        start_condition = loop_conditions.get(start, "")
        end_condition = loop_conditions.get(end, "")

        if not start_condition and not end_condition:
            errors.append(
                _error(
                    "loop_condition_missing",
                    "У цикла не задано условие: заполните поле «Условие» "
                    "у начала или у конца цикла",
                    start,
                )
            )
        elif start_condition and end_condition:
            errors.append(
                _error(
                    "loop_condition_duplicate",
                    "Условие цикла должно быть указано только в одном "
                    "из блоков (начало или конец)",
                    start,
                )
            )

    for start in loop_starts:
        if start not in start_to_end:
            errors.append(
                _error(
                    "unmatched_loop_start",
                    "У начала цикла нет парного «Конца цикла» с тем же именем",
                    start,
                )
            )

    for end in loop_ends:
        if end not in end_to_start:
            errors.append(
                _error(
                    "unmatched_loop_end",
                    "У конца цикла нет парного «Начала цикла» с тем же именем",
                    end,
                )
            )

    for start, end in start_to_end.items():
        if loop_names.get(start) != loop_names.get(end):
            errors.append(
                _error(
                    "loop_name_mismatch",
                    "Имена начала и конца цикла не совпадают: "
                    f"«{loop_names.get(start, '')}» и "
                    f"«{loop_names.get(end, '')}»",
                    start,
                )
            )

    for start in loop_starts:
        if start in start_to_end:
            continue
        name = loop_names.get(start, "")
        if name and name not in {loop_names.get(e, "") for e in loop_ends}:
            errors.append(
                _error(
                    "loop_name_mismatch",
                    f"Имя цикла «{name}» не совпадает ни с одной границей: "
                    "проверьте поле «Имя цикла» у начала и конца",
                    start,
                )
            )

    for end in loop_ends:
        if end in end_to_start:
            continue
        name = loop_names.get(end, "")
        if name and name not in {loop_names.get(s, "") for s in loop_starts}:
            errors.append(
                _error(
                    "loop_name_mismatch",
                    f"Имя цикла «{name}» не совпадает ни с одной границей: "
                    "проверьте поле «Имя цикла» у начала и конца",
                    end,
                )
            )

    bodies = _loop_bodies(loop_starts, loop_ends, adjacency, start_to_end)
    ordered = [s for s in loop_starts if bodies.get(s)]

    for index, first in enumerate(ordered):
        first_body = bodies[first]
        for second in ordered[index + 1 :]:
            second_body = bodies[second]
            common = first_body & second_body
            if not common:
                continue
            if first_body <= second_body or second_body <= first_body:
                continue
            errors.append(
                _error(
                    "improper_loop_nesting",
                    "Циклы пересекаются частично: «"
                    + loop_names.get(first, first)
                    + "» и «"
                    + loop_names.get(second, second)
                    + "». Один цикл должен целиком лежать внутри другого",
                    first,
                )
            )

    for start, end in start_to_end.items():
        body = bodies.get(start, set())
        inner = {nid for nid in body if nid != start}
        if not inner:
            errors.append(
                _error(
                    "empty_loop_body",
                    "Тело цикла «"
                    + loop_names.get(start, start)
                    + "» пустое: добавьте хотя бы один блок между "
                    "началом и концом цикла",
                    start,
                )
            )

    for start, end in start_to_end.items():
        body = bodies.get(start, set())
        if not body:
            continue

        for node_id in body:
            for target in outgoing.get(node_id, []):
                if target in body or target == end:
                    continue
                errors.append(
                    _error(
                        "loop_escape",
                        "Из тела цикла «"
                        + loop_names.get(start, start)
                        + "» есть выход наружу: уберите связь или "
                        "перенаправьте её через конец цикла",
                        node_id,
                    )
                )
