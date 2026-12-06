"""Формальная проверка схем алгоритмов по ГОСТ 19.701-90."""

from typing import Any

from .common import (
    LOOP_TYPES,
    PREDEFINED,
    SUBROUTINE,
    _name_key,
    _node_id,
    _node_text,
)
from .connectivity import (
    _validate_connector_loops,
    _validate_connectivity,
    _validate_cycles,
)
from .connectors import _merged_edges, _validate_connectors
from .graph_utils import _build_adjacency, _find_cycles
from .loops import _loop_condition, _loop_name, _validate_loops
from .structure import (
    _parse_edges,
    _parse_nodes,
    _validate_empty_program,
    _validate_node_labels,
    _validate_structure,
)
from .subprograms import _validate_subprograms

__all__ = ["validate_schema"]


# прогоняет схему по всем проверкам ГОСТа
def validate_schema(nodes: list, edges: list) -> list[dict]:
    errors: list[dict[str, Any]] = []

    nodes = nodes or []
    edges = edges or []

    node_ids, node_types, invalid_terminators = _parse_nodes(nodes, errors)

    loop_names: dict[str, str] = {}
    loop_conditions: dict[str, str] = {}
    node_texts: dict[str, str] = {}
    for node in nodes:
        node_id = _node_id(node)
        if node_id is None or node_id not in node_types:
            continue
        node_texts[node_id] = _node_text(node)
        if node_types[node_id] not in LOOP_TYPES:
            continue
        loop_names[node_id] = _loop_name(node)
        loop_conditions[node_id] = _loop_condition(node, fallback_to_label=True)

    subroutine_names: dict[str, list[str]] = {}
    subroutine_display: dict[str, str] = {}
    predefined_refs: dict[str, str] = {}
    for node in nodes:
        node_id = _node_id(node)
        if node_id is None or node_id not in node_types:
            continue
        if node_types[node_id] == SUBROUTINE:
            text = _node_text(node)
            key = _name_key(text)
            subroutine_names.setdefault(key, []).append(node_id)
            subroutine_display.setdefault(key, text)
        elif node_types[node_id] == PREDEFINED:
            ref_name = _node_text(node)
            if ref_name:
                predefined_refs[node_id] = _name_key(ref_name)

    valid_edges = _parse_edges(edges, node_types, errors)

    raw_edges = list(valid_edges)

    checked_ids = list(node_ids)

    incoming: dict[str, list[str]] = {node_id: [] for node_id in checked_ids}
    for source, target, _ in valid_edges:
        incoming[target].append(source)

    outgoing: dict[str, list[str]] = {node_id: [] for node_id in checked_ids}
    for source, target, _ in raw_edges:
        if source in outgoing:
            outgoing[source].append(target)

    # Соединители с одинаковым именем — одна логическая точка разрыва.
    # Склеенные рёбра используем только для достижимости и циклов.
    merged_edges = _merged_edges(valid_edges, nodes)

    adjacency = _build_adjacency(merged_edges)

    # Обратные дуги ищем до проверок степеней: замыкающая дуга — не лишний вход.
    cycles, back_edges = _find_cycles(checked_ids, adjacency)

    ordinary_incoming: dict[str, list[str]] = {
        node_id: [
            source
            for source in incoming[node_id]
            if (source, node_id) not in back_edges
        ]
        for node_id in checked_ids
    }

    starts, ends = _validate_structure(
        errors,
        checked_ids,
        node_types,
        invalid_terminators,
        incoming,
        outgoing,
        ordinary_incoming,
        valid_edges,
    )

    subprogram_nodes = _validate_subprograms(
        errors,
        checked_ids,
        node_types,
        subroutine_names,
        subroutine_display,
        predefined_refs,
        adjacency,
        outgoing,
    )

    _validate_connectivity(
        errors,
        checked_ids,
        node_types,
        starts,
        ends,
        adjacency,
        subprogram_nodes,
    )

    _validate_empty_program(errors, valid_edges, node_types)

    _validate_node_labels(errors, nodes, node_types)

    _validate_connectors(
        errors,
        checked_ids,
        node_types,
        incoming,
        outgoing,
        nodes,
    )

    _validate_cycles(errors, cycles, node_types)

    _validate_connector_loops(
        errors,
        checked_ids,
        node_types,
        starts,
        ends,
        adjacency,
        subprogram_nodes,
    )

    _validate_loops(
        errors,
        checked_ids,
        node_types,
        loop_names,
        loop_conditions,
        adjacency,
        outgoing,
        raw_edges,
        node_texts,
    )

    return errors
