"""Утилиты теории графов: смежность, достижимость, поиск циклов.

Модуль не знает о типах блоков и не формирует ошибок: только чистые
операции над графом. Проверки живут в соседних модулях пакета.
"""

from collections.abc import Iterable

from .common import BLACK, GRAY, WHITE


def _build_adjacency(
    edges: Iterable[tuple[str, str]],
) -> dict[str, list[str]]:
    """Строит списки смежности по направлениям source -> target."""
    adjacency: dict[str, list[str]] = {}
    for source, target in edges:
        adjacency.setdefault(source, []).append(target)
    return adjacency


def _reachable_set(
    roots: Iterable[str],
    adjacency: dict[str, list[str]],
) -> set[str]:
    """Множество узлов, достижимых из ``roots`` (обход в глубину)."""
    visited: set[str] = set()
    stack = [root for root in roots if root]

    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        stack.extend(adjacency.get(node, []))

    return visited


def _reachable_from(
    roots: Iterable[str],
    adjacency: dict[str, list[str]],
) -> set[str]:
    """Множество узлов, достижимых из указанных начальных узлов (DFS)."""
    visited: set[str] = set()
    stack = [root for root in roots if root]

    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        stack.extend(adjacency.get(node, []))

    return visited


def _reverse_graph(adjacency: dict[str, list[str]]) -> dict[str, list[str]]:
    """Обратный граф: узел -> узлы, из которых к нему ведут рёбра."""
    reverse: dict[str, list[str]] = {}
    for source, targets in adjacency.items():
        for target in targets:
            reverse.setdefault(target, []).append(source)
    return reverse


def _natural_loop(
    source: str,
    target: str,
    reverse: dict[str, list[str]],
) -> frozenset[str]:
    """Строит natural loop обратной дуги source -> target.

    Natural loop — это сам target, источник обратной дуги и все узлы,
    из которых target достижим, не проходя через него. Именно такое
    множество соответствует циклу по смыслу: в него попадает и узел,
    в который возвращается дуга, и всё тело цикла.

    Простой путь из DFS-обхода для этого не годится: узлы, которые
    уже были полностью обработаны раньше, в него не попадают, и
    вложенный цикл перестаёт выглядеть вложенным во внешний.
    """
    if source == target:
        # Обратная дуга на себя: цикл из одного узла.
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


def _find_cycles(
    node_ids: list[str],
    adjacency: dict[str, list[str]],
) -> tuple[list[tuple[str, ...]], set[tuple[str, str]]]:
    """Находит циклы и обратные дуги в обходе в глубину.

    Возвращает пару:
    * список циклов; каждый цикл — кортеж узлов, отсортированный
      по id. В множество цикла входит и узел, в который возвращается
      обратная дуга, и всё тело цикла;
    * множество обратных дуг в виде пар (source, target).

    Обратная дуга — ребро, ведущее к узлу, который уже находится
    на текущем пути обхода (серый). Именно такие рёбра замыкают цикл.
    """
    # Обратный граф нужен, чтобы от источника дуги подняться назад
    # ко всем узлам цикла.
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
                    # Ребро ведёт в несуществующий узел — его уже
                    # отловила проверка висящих рёбер.
                    continue

                if color[next_node] == GRAY:
                    # Обратная дуга: замыкает цикл на текущем пути.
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
