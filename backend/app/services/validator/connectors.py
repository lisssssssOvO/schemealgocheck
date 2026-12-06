"""Проверки соединителей (точек разрыва линии).

Соединитель либо сливает несколько входящих линий (несколько входов, 0 выходов),
либо продолжает линию (0 входов, ровно 1 выход). Пара соединителей с одинаковым
именем — это одна логическая точка: вторая половина линии.
"""

from typing import Any

from .common import CONNECTOR, _error, _name_key, _node_id, _node_text


# раскладывает соединители по именам
def _connector_names(
    nodes: list,
) -> tuple[dict[str, list[str]], dict[str, str]]:
    by_name: dict[str, list[str]] = {}
    display: dict[str, str] = {}

    for node in nodes:
        node_id = _node_id(node)
        if node_id is None:
            continue
        data = node.get("data")
        node_type = None
        if isinstance(data, dict):
            node_type = data.get("nodeType") or data.get("type")
        if node_type is None:
            node_type = node.get("type")
        if node_type != CONNECTOR:
            continue

        text = _node_text(node)
        key = _name_key(text)
        by_name.setdefault(key, []).append(node_id)
        display.setdefault(key, text)

    return by_name, display


# проверяет направления и парность имён
def _validate_connectors(
    errors: list[dict[str, Any]],
    checked_ids: list[str],
    node_types: dict[str, str | None],
    incoming: dict[str, list[str]],
    outgoing: dict[str, list[str]],
    nodes: list,
) -> set[str]:
    connector_ids = [
        node_id
        for node_id in checked_ids
        if node_types[node_id] == CONNECTOR
    ]

    # Направление: либо только входы, либо только один выход.
    for node_id in connector_ids:
        in_count = len(incoming[node_id])
        out_count = len(outgoing[node_id])

        if in_count and out_count:
            errors.append(
                _error(
                    "connector_mixed_direction",
                    "У соединителя есть и входы, и выход: соединитель либо "
                    "сливает несколько входящих линий, либо продолжает одну "
                    "линию одним выходом",
                    node_id,
                )
            )
        elif not in_count and not out_count:
            errors.append(
                _error(
                    "connector_empty",
                    "Соединитель ни с чем не соединён: у него должен быть "
                    "хотя бы один вход или один выход",
                    node_id,
                )
            )
        elif in_count == 0 and out_count > 1:
            errors.append(
                _error(
                    "connector_degree",
                    "У соединителя-продолжения должен быть ровно один выход, "
                    f"а найдено {out_count}",
                    node_id,
                )
            )

    by_name, display = _connector_names(nodes)

    # Прямая стрелка между парными соединителями недопустима: пара и так
    # обозначает одну логическую точку, стрелка между ними — петля.
    direct_link: set[tuple[str, str]] = set()
    for key, node_ids in by_name.items():
        if not key or len(node_ids) != 2:
            continue
        first, second = node_ids
        direct_link.add((first, second))
        direct_link.add((second, first))

    reported_pairs: set[frozenset[str]] = set()
    for source, targets in outgoing.items():
        for target in targets:
            if (source, target) not in direct_link:
                continue
            pair = frozenset({source, target})
            if pair in reported_pairs:
                continue
            reported_pairs.add(pair)
            errors.append(
                _error(
                    "connector_pair_linked",
                    "Соединители с одинаковым именем не могут быть соединены "
                    "стрелкой напрямую.",
                    source,
                )
            )

    for key, node_ids in by_name.items():
        # Безымянный соединитель пары не требует: склеивать нечего.
        if not key:
            continue

        present = [node_id for node_id in node_ids if node_id in checked_ids]
        if not present:
            continue

        if len(present) == 1:
            errors.append(
                _error(
                    "connector_unmatched",
                    "У соединителя «"
                    + (display.get(key) or key)
                    + "» нет пары: добавьте второй соединитель с тем же "
                    "именем или уберите имя",
                    present[0],
                )
            )
        elif len(present) > 2:
            errors.append(
                _error(
                    "connector_duplicate",
                    "Соединителей с именем «"
                    + (display.get(key) or key)
                    + "» больше двух: пара — это ровно два соединителя",
                    present[0],
                )
            )

    return set(connector_ids)


# рёбра, «склеенные» по парам соединителей с одинаковым именем
def _merged_edges(
    edges: list[tuple[str, str, dict[str, Any]]],
    nodes: list,
) -> list[tuple[str, str]]:
    """Стягивает парные соединители в один логический узел.

    Пара с одинаковым именем — одна точка разрыва, поэтому в графе она
    должна быть ровно одним узлом. Дублировать рёбра нельзя: лишние пути
    ломают поиск обратных дуг и дают ложные «нет входящих связей».
    """
    by_name, _display = _connector_names(nodes)
    representative: dict[str, str] = {}
    for node_ids in by_name.values():
        if len(node_ids) != 2:
            continue
        first, second = node_ids
        representative[first] = first
        representative[second] = first

    def canonical(node_id: str) -> str:
        return representative.get(node_id, node_id)

    merged: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    for source, target, _edge in edges:
        start = canonical(source)
        end = canonical(target)
        # Петля, возникшая из-за стягивания пары, — не настоящая дуга.
        # Исходную петлю узла (source == target) сохраняем.
        if start == end and source != target:
            continue
        pair = (start, end)
        if pair in seen:
            continue
        seen.add(pair)
        merged.append(pair)

    return merged
