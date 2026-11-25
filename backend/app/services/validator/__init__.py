"""Формальная проверка схем алгоритмов по ГОСТ 19.701-90.

Проверки соответствуют разделу «Проверки, реализуемые валидатором»
в docs/gost_19_701_90.md. Семантика алгоритма не проверяется:
валидатор находит только синтаксические ошибки построения схемы.

Типы ``comment`` и ``connector`` в текущей версии приложения не
используются:
* комментарий — визуальная аннотация, он исключён из всех проверок
  (степень, достижимость, циклы);
* соединитель остаётся в графе, чтобы не разрывать поток соседних
  блоков, но правила степени к нему не применяются.

Блоки «начало» и «конец» могут приходить как один тип ``terminator``:
роль определяется по тексту внутри блока (см. ``_terminator_role``).

Если такие узлы встретятся в старых схемах, ошибок из-за них не будет.

Пакет разбит по темам:

* :mod:`.common` — константы и утилиты разбора узлов и рёбер;
* :mod:`.graph_utils` — смежность, достижимость, поиск циклов;
* :mod:`.structure` — разбор схемы и структурные проверки блоков;
* :mod:`.connectivity` — достижимость и циклы на обратных дугах;
* :mod:`.loops` — границы цикла (``loop_start`` / ``loop_end``);
* :mod:`.subprograms` — подпрограммы и предопределённые процессы.

Публичная точка входа — :func:`validate_schema`.
"""

from typing import Any

from .common import (
    COMMENT,
    LOOP_TYPES,
    PREDEFINED,
    SUBROUTINE,
    _name_key,
    _node_id,
    _node_text,
)
from .connectivity import _validate_connectivity, _validate_cycles
from .graph_utils import _build_adjacency, _find_cycles
from .loops import _loop_condition, _loop_name, _validate_loops
from .structure import (
    _parse_edges,
    _parse_nodes,
    _validate_empty_program,
    _validate_structure,
)
from .subprograms import _validate_subprograms

__all__ = ["validate_schema"]


def validate_schema(nodes: list, edges: list) -> list[dict]:
    """Проверяет схему и возвращает список найденных ошибок.

    Пустой список означает, что схема прошла все проверки.
    Каждая ошибка — словарь ``{"code", "message", "element_id"}``,
    где ``element_id`` — id узла или ребра, если ошибка к нему относится.
    """
    errors: list[dict[str, Any]] = []

    nodes = nodes or []
    edges = edges or []

    # --- Разбор узлов -------------------------------------------------
    node_ids, node_types, invalid_terminators = _parse_nodes(nodes, errors)

    # Комментарий — визуальная аннотация, а не блок алгоритма: он
    # полностью исключается из проверок. Соединитель остаётся в графе
    # (чтобы не разрывать поток), но правила степени к нему не
    # применяются — его нет в SINGLE_IN_SINGLE_OUT_TYPES.
    annotation_ids = {
        node_id
        for node_id in node_ids
        if node_types[node_id] == COMMENT
    }

    # Данные границ цикла: имена и условия лежат в data узла.
    loop_names: dict[str, str] = {}
    loop_conditions: dict[str, str] = {}
    for node in nodes:
        node_id = _node_id(node)
        if node_id is None or node_id not in node_types:
            continue
        if node_types[node_id] not in LOOP_TYPES:
            continue
        loop_names[node_id] = _loop_name(node)
        loop_conditions[node_id] = _loop_condition(node)

    # Границы подпрограмм: терминаторы с текстом-именем, сгруппированные
    # по этому имени (без учёта регистра и лишних пробелов).
    subroutine_names: dict[str, list[str]] = {}
    subroutine_display: dict[str, str] = {}
    # Предопределённые процессы: id блока -> ключ вызываемой подпрограммы.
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

    # --- Разбор рёбер, проверка 8 (висящие рёбра) ---------------------
    valid_edges = _parse_edges(edges, node_types, annotation_ids, errors)

    # Исходные рёбра нужны для подсчёта степеней: по ГОСТ 4.3.1.1
    # у блока один выход — та линия, что идёт в приёмник.
    raw_edges = list(valid_edges)

    # Комментарии не участвуют в проверках: ни степень, ни достижимость,
    # ни циклы. Соединитель остаётся участником графа, но без правил
    # степени — он нужен, чтобы корректно считать поток соседних блоков.
    checked_ids = [
        node_id for node_id in node_ids if node_id not in annotation_ids
    ]

    incoming: dict[str, list[str]] = {node_id: [] for node_id in checked_ids}
    for source, target, _ in valid_edges:
        incoming[target].append(source)

    outgoing: dict[str, list[str]] = {node_id: [] for node_id in checked_ids}
    for source, target, _ in raw_edges:
        if source in outgoing:
            outgoing[source].append(target)

    # Граф для достижимости и циклов.
    adjacency = _build_adjacency(
        (source, target) for source, target, _ in valid_edges
    )

    # --- Проверка направления связей убрана ---------------------------
    # Геометрическая проверка (edge_direction) удалена: её нет в списке
    # «Проверки, реализуемые валидатором» в docs/gost_19_701_90.md,
    # и она давала ложные срабатывания при нестандартной, но корректной
    # раскладке блоков. Поток алгоритма описывается связями, а не
    # экранными координатами.

    # Обратные дуги ищутся до проверок степеней: они замыкают цикл
    # и не должны считаться «лишним» входом у блока, к которому ведут.
    cycles, back_edges = _find_cycles(checked_ids, adjacency)

    # Входящие рёбра без обратных дуг. Именно они проверяются
    # правилами 5 и 6: у блока внутри цикла один «обычный» вход,
    # а замыкающая дуга входом не считается.
    #
    # Исходящие рёбра считаются все: обратная дуга — это обычный
    # выход из своего блока, просто ведущий назад по схеме.
    # Если исключить её и из выходов, у последнего блока тела цикла
    # не останется ни одного выхода и правило 5 станет невыполнимым.
    ordinary_incoming: dict[str, list[str]] = {
        node_id: [
            source
            for source in incoming[node_id]
            if (source, node_id) not in back_edges
        ]
        for node_id in checked_ids
    }

    # --- Проверки 1–7: блоки, степени, подписи ветвей -----------------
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

    # --- Проверки 9 и 10: подпрограммы, затем связность ---------------
    # Подпрограммы — отдельные фрагменты, вызываемые по ссылке. Их
    # узлы не обязаны быть достижимы из «Начала» основной схемы.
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

    # --- Проверка 11: после start не может сразу идти end -------------
    _validate_empty_program(errors, valid_edges, node_types)

    # --- Проверки 12 и 13: циклы --------------------------------------
    # Циклы и обратные дуги найдены выше, до проверок степеней.
    _validate_cycles(errors, cycles, node_types)

    # --- Проверки 14–18: циклы с границами (loop_start / loop_end) ----
    _validate_loops(
        errors,
        checked_ids,
        node_types,
        loop_names,
        loop_conditions,
        adjacency,
        outgoing,
        raw_edges,
    )

    return errors
