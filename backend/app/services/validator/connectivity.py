"""Проверки связности и циклов на обратных дугах."""

from typing import Any

from .common import DECISION, INVALID_TERMINATOR, START, _error
from .graph_utils import _reachable_from


# проверяет, что от начала можно дойти до конца
def _validate_connectivity(
    errors: list[dict[str, Any]],
    checked_ids: list[str],
    node_types: dict[str, str | None],
    starts: list[str],
    ends: list[str],
    adjacency: dict[str, list[str]],
    subprogram_nodes: set[str],
) -> None:
    reachable = _reachable_from(starts, adjacency)

    if starts and ends:
        if not any(end in reachable for end in ends):
            errors.append(
                _error(
                    "end_unreachable",
                    "Из блока «начало» не достижим ни один блок «конец»",
                    starts[0],
                )
            )

    for node_id in checked_ids:
        if node_types[node_id] == START:
            continue
        if node_types[node_id] == INVALID_TERMINATOR:
            continue
        if node_id in subprogram_nodes:
            continue
        if node_id not in reachable:
            errors.append(
                _error(
                    "unreachable_node",
                    "Блок недостижим из блока «начало»",
                    node_id,
                )
            )


# ищет цикл без тела и частичные пересечения
def _validate_cycles(
    errors: list[dict[str, Any]],
    cycles: list[tuple[str, ...]],
    node_types: dict[str, str | None],
) -> None:
    for cycle in cycles:
        if len(cycle) == 1 and node_types.get(cycle[0]) == DECISION:
            errors.append(
                _error(
                    "cycle_without_body",
                    "Цикл состоит из одного блока «решение» с обратной связью "
                    "на себя: у цикла нет тела",
                    cycle[0],
                )
            )

    for index, first in enumerate(cycles):
        first_set = set(first)
        for second in cycles[index + 1 :]:
            second_set = set(second)
            common = first_set & second_set
            if not common:
                continue
            if first_set <= second_set or second_set <= first_set:
                continue
            errors.append(
                _error(
                    "cycles_partial_overlap",
                    "Циклы частично пересекаются: "
                    + ", ".join(sorted(common))
                    + ". Циклы должны либо не пересекаться, либо один "
                    "должен полностью вкладываться в другой",
                    sorted(common)[0],
                )
            )
