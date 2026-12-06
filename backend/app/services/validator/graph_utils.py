"""Смежность, достижимость, поиск циклов."""

from collections.abc import Iterable

from .common import BLACK, GRAY, WHITE


# строит граф из рёбер
def _build_adjacency(
    edges: Iterable[tuple[str, str]],
) -> dict[str, list[str]]:
    adjacency: dict[str, list[str]] = {}
    for source, target in edges:
        adjacency.setdefault(source, []).append(target)
    return adjacency


# собирает всё, до чего можно дойти
def _reachable_set(
    roots: Iterable[str],
    adjacency: dict[str, list[str]],
) -> set[str]:
    visited: set[str] = set()
    stack = [root for root in roots if root]

    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        stack.extend(adjacency.get(node, []))

    return visited


# то же самое, но для внешних вызовов
def _reachable_from(
    roots: Iterable[str],
    adjacency: dict[str, list[str]],
) -> set[str]:
    visited: set[str] = set()
    stack = [root for root in roots if root]

    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        stack.extend(adjacency.get(node, []))

    return visited


# переворачивает рёбра
def _reverse_graph(adjacency: dict[str, list[str]]) -> dict[str, list[str]]:
    reverse: dict[str, list[str]] = {}
    for source, targets in adjacency.items():
        for target in targets:
            reverse.setdefault(target, []).append(source)
    return reverse


# Узел принадлежит циклу, если из него достижим конец обратной дуги,
# а сама дуга достижима обратно.
def _natural_loop(
    source: str,
    target: str,
    reverse: dict[str, list[str]],
) -> frozenset[str]:
    if source == target:
        return frozenset({target})

    loop = {target, source}
    stack = [source]

    while stack:
        node = stack.pop()
        for predecessor in reverse.get(node, []):
            if predecessor not in loop:
                loop.add(predecessor)
                stack.append(predecessor)

    return frozenset(loop)


# Возвращает найденные циклы и множество обратных дуг, чтобы не считать их
# лишними входами при проверке степеней.
def _find_cycles(
    node_ids: list[str],
    adjacency: dict[str, list[str]],
) -> tuple[list[tuple[str, ...]], set[tuple[str, str]]]:
    reverse: dict[str, list[str]] = {node_id: [] for node_id in node_ids}
    for source, targets in adjacency.items():
        for target in targets:
            if target in reverse and source in reverse:
                reverse[target].append(source)

    color = {node_id: WHITE for node_id in node_ids}
    found: dict[frozenset[str], tuple[str, ...]] = {}
    back_edges: set[tuple[str, str]] = set()

    for root in node_ids:
        if color[root] != WHITE:
            continue

        color[root] = GRAY
        stack = [root]
        position = {root: 0}

        while stack:
            node = stack[-1]
            neighbours = adjacency.get(node, [])

            if position[node] < len(neighbours):
                next_node = neighbours[position[node]]
                position[node] += 1

                if next_node not in color:
                    continue

                if color[next_node] == GRAY:
                    back_edges.add((node, next_node))
                    loop = _natural_loop(node, next_node, reverse)
                    found.setdefault(loop, tuple(sorted(loop)))
                elif color[next_node] == WHITE:
                    color[next_node] = GRAY
                    position[next_node] = 0
                    stack.append(next_node)
            else:
                stack.pop()
                color[node] = BLACK

    return list(found.values()), back_edges
