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

Если такие узлы встретятся в старых схемах, ошибок из-за них не будет.
"""

from collections.abc import Iterable
from typing import Any

# Типы узлов, у которых ровно один вход и ровно один выход.
# Правило 5 из документа. Кроме основных символов процесса сюда
# входят «Данные» (раздел 3) и обе части «Границ цикла» (раздел 4):
# у них тоже линейное участие в потоке.
SINGLE_IN_SINGLE_OUT_TYPES = frozenset(
    {
        "process",
        "io",
        "predefined",
        "data",
        "loop_start",
        "loop_end",
    }
)

START = "start"
END = "end"
DECISION = "decision"
CONNECTOR = "connector"

# Тип визуальной аннотации: не блок алгоритма, в проверках не участвует.
COMMENT = "comment"

# Метки цветов для обхода в глубину.
WHITE = 0  # узел ещё не посещён
GRAY = 1  # узел на текущем пути обхода
BLACK = 2  # узел полностью обработан


def _error(code: str, message: str, element_id: str | None = None) -> dict[str, Any]:
    """Собирает словарь ошибки в едином формате."""
    return {"code": code, "message": message, "element_id": element_id}


def _node_id(node: Any) -> str | None:
    """Достаёт id узла строкой. Возвращает None, если id нет."""
    if not isinstance(node, dict):
        return None
    raw = node.get("id")
    if raw is None or raw == "":
        return None
    return str(raw)


def _node_type(node: Any) -> str | None:
    """Достаёт тип узла по ГОСТ.

    Порядок поиска:
    * ``data.nodeType`` — так тип хранит холст (@xyflow/react занимает
      поле ``type`` именем компонента рендера, например ``gost``);
    * ``data.type`` — распространённый вариант оформления;
    * ``type`` — старый формат, где тип лежал прямо в узле.

    Значение ``gost`` — имя компонента, а не тип блока по ГОСТ,
    поэтому оно пропускается.
    """
    if not isinstance(node, dict):
        return None

    data = node.get("data")
    if isinstance(data, dict):
        for key in ("nodeType", "type"):
            raw = data.get(key)
            if raw is not None and str(raw) != "":
                return str(raw)

    raw = node.get("type")
    if raw is None or str(raw) in ("", "gost", "default"):
        return None
    return str(raw)


def _edge_id(edge: dict[str, Any]) -> str | None:
    raw = edge.get("id")
    if raw is None or raw == "":
        return None
    return str(raw)


def _edge_end(edge: dict[str, Any], key: str) -> str | None:
    """Достаёт source или target ребра строкой. Пустое значение — None."""
    raw = edge.get(key)
    if raw is None or raw == "":
        return None
    return str(raw)


def _edge_label(edge: dict[str, Any]) -> str:
    """Достаёт подпись ребра: поле label, иначе data.label."""
    raw = edge.get("label")
    if raw is None:
        data = edge.get("data")
        if isinstance(data, dict):
            raw = data.get("label")
    if raw is None:
        return ""
    return str(raw).strip()


def _build_adjacency(
    edges: Iterable[tuple[str, str]],
) -> dict[str, list[str]]:
    """Строит списки смежности по направлениям source -> target."""
    adjacency: dict[str, list[str]] = {}
    for source, target in edges:
        adjacency.setdefault(source, []).append(target)
    return adjacency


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
    node_ids: list[str] = []
    node_types: dict[str, str | None] = {}

    for node in nodes:
        node_id = _node_id(node)
        if node_id is None or node_id in node_types:
            continue
        node_ids.append(node_id)
        node_types[node_id] = _node_type(node)

    # Комментарий — визуальная аннотация, а не блок алгоритма: он
    # полностью исключается из проверок. Соединитель остаётся в графе
    # (чтобы не разрывать поток), но правила степени к нему не
    # применяются — его нет в SINGLE_IN_SINGLE_OUT_TYPES.
    annotation_ids = {
        node_id
        for node_id in node_ids
        if node_types[node_id] == COMMENT
    }

    # --- Разбор рёбер, проверка 8 (висящие рёбра) ---------------------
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

    # --- Проверка 1: ровно один start ---------------------------------
    starts = [nid for nid in checked_ids if node_types[nid] == START]
    ends = [nid for nid in checked_ids if node_types[nid] == END]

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

    # --- Проверка 5: ровно один вход и один выход ---------------------
    # Вход считается без обратных дуг (см. ordinary_incoming выше).
    # Проверка распространяется и на символы данных, и на
    # специфические символы процесса: у них тоже линейное участие
    # в потоке — один вход, один выход.
    for node_id in checked_ids:
        if node_types[node_id] not in SINGLE_IN_SINGLE_OUT_TYPES:
            continue

        in_count = len(ordinary_incoming[node_id])
        out_count = len(outgoing[node_id])
        if in_count != 1 or out_count != 1:
            errors.append(
                _error(
                    "node_degree",
                    "У блока должно быть ровно одно входящее и ровно одно "
                    f"исходящее ребро, а найдено {in_count} и {out_count}",
                    node_id,
                )
            )

    # --- Проверка 6: у decision один вход и минимум два выхода --------
    for node_id in checked_ids:
        if node_types[node_id] != DECISION:
            continue

        in_count = len(ordinary_incoming[node_id])
        out_count = len(outgoing[node_id])

        if in_count != 1:
            errors.append(
                _error(
                    "decision_incoming",
                    "У блока «решение» должно быть ровно одно входящее "
                    f"ребро, а найдено {in_count}",
                    node_id,
                )
            )
        if out_count < 2:
            errors.append(
                _error(
                    "decision_outgoing",
                    "У блока «решение» должно быть не меньше двух исходящих "
                    f"рёбер, а найдено {out_count}",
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

    # --- Проверки 9 и 10: связность -----------------------------------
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
        # Соединитель не проверяется: он не участвует в потоке как
        # блок алгоритма, поэтому требование достижимости к нему
        # не применяется.
        if node_types[node_id] == CONNECTOR:
            continue
        if node_id not in reachable:
            errors.append(
                _error(
                    "unreachable_node",
                    "Блок недостижим из блока «начало»",
                    node_id,
                )
            )

    # --- Проверка 11: после start не может сразу идти end ------------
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

    # --- Проверки 12 и 13: циклы --------------------------------------
    # Циклы и обратные дуги найдены выше, до проверок степеней.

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

    return errors
