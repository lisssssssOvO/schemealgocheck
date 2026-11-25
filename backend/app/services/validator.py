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
"""

from collections.abc import Iterable
from typing import Any

# Типы узлов, у которых проверяется степень участия в потоке.
# По ГОСТ 4.2.3 ветви могут сходиться, поэтому входов может быть
# несколько; выход же у линейного блока всегда один.
#
# «Границы цикла» (loop_start / loop_end) сюда пока не входят:
# для них будут отдельные проверки, а общее правило степени к ним
# временно не применяется.
SINGLE_IN_SINGLE_OUT_TYPES = frozenset(
    {
        "process",
        "io",
        "predefined",
        "data",
    }
)

START = "start"
END = "end"
DECISION = "decision"
CONNECTOR = "connector"

# Границы цикла: пара блоков, ограничивающая тело цикла.
LOOP_START = "loop_start"
LOOP_END = "loop_end"
LOOP_TYPES = frozenset({LOOP_START, LOOP_END})

# Тип визуальной аннотации: не блок алгоритма, в проверках не участвует.
COMMENT = "comment"

# Единый тип для блоков «начало» и «конец»: роль задаётся текстом.
TERMINATOR = "terminator"

# Терминатор с произвольным текстом — граница подпрограммы.
# Имя подпрограммы берётся из текста блока.
SUBROUTINE = "subroutine"

# Предопределённый процесс: ссылается на подпрограмму по имени.
PREDEFINED = "predefined"

# Роль терминатора, которую не удалось определить по тексту.
INVALID_TERMINATOR = "invalid_terminator"

# Слова, по которым распознаётся роль терминатора (без учёта регистра).
TERMINATOR_START_WORDS = ("начало", "start")
TERMINATOR_END_WORDS = ("конец", "end")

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


def _node_text(node: Any) -> str:
    """Достаёт текст внутри блока.

    Холст хранит подпись в ``data.label``; встречаются также
    ``data.text`` и ``text``. Значение приводится к строке и
    обрезается по краям.
    """
    if not isinstance(node, dict):
        return ""

    data = node.get("data")
    if isinstance(data, dict):
        for key in ("label", "text"):
            raw = data.get(key)
            if raw is not None and str(raw).strip() != "":
                return str(raw).strip()

    raw = node.get("text")
    if raw is not None:
        return str(raw).strip()

    return ""


def _terminator_role(node: Any) -> str | None:
    """Определяет роль блока-терминатора по тексту внутри.

    Блоки «начало» и «конец» рисуются одинаково, различаются только
    надписью. Поэтому тип ``terminator`` уточняется по тексту:

    * «начало» / «start» → ``start``;
    * «конец» / «end» → ``end``;
    * иначе → ``None`` (роль не определена, будет ошибка).

    Сравнение нечувствительно к регистру.
    """
    text = _node_text(node).lower()
    if not text:
        return None

    if any(word in text for word in TERMINATOR_START_WORDS):
        return START
    if any(word in text for word in TERMINATOR_END_WORDS):
        return END
    return None


def _node_data_str(node: Any, key: str) -> str:
    """Достаёт строковое поле из ``data`` узла (пустое, если нет)."""
    if not isinstance(node, dict):
        return ""
    data = node.get("data")
    if not isinstance(data, dict):
        return ""
    raw = data.get(key)
    if raw is None:
        return ""
    return str(raw).strip()


def _loop_name(node: Any) -> str:
    """Имя цикла из ``data.loopName``."""
    return _node_data_str(node, "loopName")


def _loop_condition(node: Any) -> str:
    """Условие цикла из ``data.condition``."""
    return _node_data_str(node, "condition")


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


def _name_key(value: str) -> str:
    """Ключ для сравнения имён подпрограмм.

    Регистр и лишние пробелы не должны мешать сопоставлению: имя,
    набранное как «Sort» в границе и «sort» в предопределённом
    процессе, обозначает одну и ту же подпрограмму.
    """
    return " ".join(value.split()).casefold()


def _reverse_graph(adjacency: dict[str, list[str]]) -> dict[str, list[str]]:
    """Обратный граф: узел -> узлы, из которых к нему ведут рёбра."""
    reverse: dict[str, list[str]] = {}
    for source, targets in adjacency.items():
        for target in targets:
            reverse.setdefault(target, []).append(source)
    return reverse


def _loop_bodies(
    loop_starts: list[str],
    loop_ends: list[str],
    adjacency: dict[str, list[str]],
    start_to_end: dict[str, str],
) -> dict[str, set[str]]:
    """Тело каждого цикла: узлы между его loop_start и loop_end.

    Тело — это пересечение двух множеств:

    * узлы, достижимые из ``loop_start``;
    * узлы, из которых достижим ``loop_end`` этой же пары.

    Такой подход отсекает всё, что лежит «в обход» цикла: узел, до
    которого можно дойти от начала, но из которого нельзя прийти к
    концу, телом не является. Именно это позволяет заметить побег
    наружу — ребро из тела к такому узлу.

    Границы вложенных циклов в тело входят: они часть внешнего тела.
    Свой ``loop_end`` в тело не включается — он закрывает цикл.
    """
    # Обратный граф: от конца цикла поднимаемся к его предшественникам.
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


def _subroutine_bounds(
    subroutine_names: dict[str, list[str]],
) -> tuple[
    dict[str, tuple[str, str]],
    list[tuple[str, str]],
    dict[str, list[str]],
]:
    """Разбирает границы подпрограмм по именам.

    Возвращает три структуры:

    * ``pairs`` — имя -> пара границ (ровно две);
    * ``singles`` — границы без пары: (имя, id границы);
    * ``duplicates`` — имя -> все его границы, если их больше двух.
    """
    pairs: dict[str, tuple[str, str]] = {}
    singles: list[tuple[str, str]] = []
    duplicates: dict[str, list[str]] = {}

    for name, node_ids in subroutine_names.items():
        if not name:
            continue
        if len(node_ids) == 1:
            singles.append((name, node_ids[0]))
        elif len(node_ids) == 2:
            pairs[name] = (node_ids[0], node_ids[1])
        else:
            duplicates[name] = list(node_ids)

    return pairs, singles, duplicates


def _subroutine_bodies(
    pairs: dict[str, tuple[str, str]],
    adjacency: dict[str, list[str]],
) -> dict[str, set[str]]:
    """Тело каждой подпрограммы: узлы, лежащие между её границами.

    Направление потока внутри подпрограммы заранее неизвестно — границы
    равноправны. Поэтому тело считается в обе стороны:

    * узлы, достижимые из первой границы и приводящие ко второй;
    * узлы, достижимые из второй границы и приводящие к первой.

    Пересечение «вперёд от одной, назад от другой» отсекает всё, что
    лежит в обход: узел, до которого можно дойти от границы, но из
    которого нельзя прийти к парной границе, телом не является. Именно
    это делает заметным побег — ребро из тела к такому узлу.

    Сами границы в тело не входят: они обрамляют подпрограмму.
    """
    reverse = _reverse_graph(adjacency)

    bodies: dict[str, set[str]] = {}

    for name, (first, second) in pairs.items():
        forward = _reachable_set([first], adjacency) & _reachable_set(
            [second], reverse
        )
        backward = _reachable_set([second], adjacency) & _reachable_set(
            [first], reverse
        )
        body = forward | backward
        body.discard(first)
        body.discard(second)
        bodies[name] = body

    return bodies


def _loop_pairs(
    loop_starts: list[str],
    loop_ends: list[str],
    loop_names: dict[str, str],
    adjacency: dict[str, list[str]],
) -> tuple[dict[str, str], dict[str, str]]:
    """Сопоставляет loop_start и loop_end по имени.

    Возвращает две карты: ``start -> end`` и ``end -> start``.
    Пары строятся только по совпадающему непустому имени; при
    дубликатах имени берётся первая подходящая концевая граница.
    """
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
    # Терминаторы, у которых роль по тексту определить не удалось.
    invalid_terminators: list[str] = []

    for node in nodes:
        node_id = _node_id(node)
        if node_id is None:
            continue

        # Дубликат id — ошибка схемы. Раньше такой узел молча
        # отбрасывался, и часть графа просто исчезала из проверок.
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
    # Вход считается без обратных дуг (см. ordinary_incoming выше).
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

    # --- Проверки 9 и 10: связность -----------------------------------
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
        # Некорректный терминатор уже дал свою ошибку: дополнительно
        # ругаться на его недостижимость было бы шумом.
        if node_types[node_id] == INVALID_TERMINATOR:
            continue
        # Узлы подпрограмм живут отдельным фрагментом схемы.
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


def _validate_subprograms(
    errors: list[dict[str, Any]],
    checked_ids: list[str],
    node_types: dict[str, str | None],
    subroutine_names: dict[str, list[str]],
    subroutine_display: dict[str, str],
    predefined_refs: dict[str, str],
    adjacency: dict[str, list[str]],
    outgoing: dict[str, list[str]],
) -> set[str]:
    """Проверки подпрограмм и ссылок на них из предопределённых процессов.

    Подпрограмма — это два терминатора с одинаковым именем (любой
    текст, кроме «Начало»/«Конец») и тело между ними. Предопределённый
    процесс ссылается на подпрограмму по своей надписи.

    Ключи в ``subroutine_names`` и ``predefined_refs`` нормализованы
    :func:`_name_key`, поэтому регистр и лишние пробелы не мешают
    сопоставлению. В тексты ошибок попадает исходное написание имени.

    Возвращает множество id узлов, принадлежащих подпрограммам: границы
    и тела. Эти узлы не участвуют в проверке достижимости основной
    схемы — подпрограмма это отдельный фрагмент, вызываемый по ссылке.
    """
    pairs, singles, duplicates = _subroutine_bounds(subroutine_names)
    bodies = _subroutine_bodies(pairs, adjacency)

    # Все узлы, причастные к подпрограммам: границы известных имён,
    # тела и всё, что достижимо из границ. Нужны вызывающему коду,
    # чтобы не требовать достижимости из «Начала» основной схемы.
    owned: set[str] = set()
    for name, node_ids in subroutine_names.items():
        if not name:
            continue
        owned.update(nid for nid in node_ids if nid in checked_ids)

    bound_ids = [
        nid
        for node_ids in subroutine_names.values()
        for nid in node_ids
        if nid in checked_ids
    ]
    reachable_from_bounds = _reachable_set(bound_ids, adjacency)
    owned.update(nid for nid in reachable_from_bounds if nid in checked_ids)

    # --- 1. Граница без парной границы --------------------------------
    # Один терминатор с именем подпрограммы: второй потерян или имя
    # написано иначе.
    for name, node_id in singles:
        if node_id not in checked_ids:
            continue
        errors.append(
            _error(
                "subprogram_unmatched",
                "У границы подпрограммы «"
                + subroutine_display.get(name, name)
                + "» нет парной границы: второй терминатор с тем же "
                "именем не найден",
                node_id,
            )
        )

    # --- 2. Одна подпрограмма объявлена несколько раз -----------------
    # Больше двух терминаторов с одним именем: непонятно, какие из них
    # образуют пару.
    for name, node_ids in duplicates.items():
        present = [nid for nid in node_ids if nid in checked_ids]
        if not present:
            continue
        errors.append(
            _error(
                "subprogram_duplicate",
                "Подпрограмма «"
                + subroutine_display.get(name, name)
                + "» объявлена несколько раз: оставьте одну пару границ "
                "с этим именем",
                present[0],
            )
        )

    # --- 3. Тело подпрограммы ----------------------------------------
    for name, (first, second) in pairs.items():
        body = bodies.get(name, set())
        owned.update(body)
        anchor = first if first in checked_ids else second
        display = subroutine_display.get(name, name)

        if not body:
            errors.append(
                _error(
                    "subprogram_body_empty",
                    f"Тело подпрограммы «{display}» пустое: добавьте хотя "
                    "бы один блок между её границами",
                    anchor,
                )
            )
            continue

        # --- 4. Изоляция подпрограммы --------------------------------
        # Из тела можно выйти только на собственную границу. Переход к
        # любому узлу вне подпрограммы — побег.
        bounds = {first, second}
        for node_id in body:
            for target in outgoing.get(node_id, []):
                if target in body or target in bounds:
                    continue
                errors.append(
                    _error(
                        "subprogram_escape",
                        "Из тела подпрограммы «"
                        + display
                        + "» есть выход наружу: уберите связь или "
                        "перенаправьте её через границу подпрограммы",
                        node_id,
                    )
                )

    # --- 5. Ссылка предопределённого процесса ------------------------
    # Блок ссылается по имени на подпрограмму, которой на холсте нет.
    for node_id, ref_key in predefined_refs.items():
        if node_id not in checked_ids:
            continue
        # Имя на холсте есть — о неполноте пары уже сообщают проверки
        # границ, дублировать это ещё и ссылкой было бы шумом.
        if ref_key in pairs or ref_key in subroutine_names:
            continue

        errors.append(
            _error(
                "predefined_unmatched",
                "Предопределённый процесс «"
                + subroutine_display.get(ref_key, ref_key)
                + "» ссылается на подпрограмму, которой нет на схеме: "
                "добавьте пару терминаторов с этим именем",
                node_id,
            )
        )

    return owned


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
    """Проверки парности, имени, условия, вложенности и изоляции циклов.

    Цикл на схеме обозначается парой блоков: ``loop_start`` открывает
    тело, ``loop_end`` закрывает. Пара связывается по имени
    (``data.loopName``), поэтому имя — обязательный реквизит обоих
    блоков.
    """
    loop_starts = [
        nid for nid in checked_ids if node_types[nid] == LOOP_START
    ]
    loop_ends = [nid for nid in checked_ids if node_types[nid] == LOOP_END]

    if not loop_starts and not loop_ends:
        return

    # --- 1. Имя цикла -------------------------------------------------
    # Имя должно быть у обеих границ и совпадать у парных блоков.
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

    # --- 2. Условие цикла ---------------------------------------------
    # Условие задаётся ровно в одном месте пары: либо у начала, либо
    # у конца. Оно обязательно, но дублировать его нельзя — иначе
    # непонятно, какое из двух значений считать рабочим.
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

    # --- 3. Парность --------------------------------------------------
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

    # Имена парных блоков должны совпадать — иначе это разные циклы.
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

    # Непарные границы с непустым именем: имя есть, но пары нет.
    # Это тоже рассогласование имени, а не только отсутствие пары.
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

    # --- 4. Вложенность -----------------------------------------------
    # Циклы вкладываются как скобки: либо не пересекаются, либо один
    # целиком внутри другого. Частичное пересечение — ошибка.
    bodies = _loop_bodies(loop_starts, loop_ends, adjacency, start_to_end)
    ordered = [s for s in loop_starts if bodies.get(s)]

    for index, first in enumerate(ordered):
        first_body = bodies[first]
        for second in ordered[index + 1 :]:
            second_body = bodies[second]
            common = first_body & second_body
            if not common:
                continue
            # Полное вложение в любую сторону допустимо.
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

    # --- 5. Тело цикла не пустое --------------------------------------
    # Между началом и концом должен быть хотя бы один блок. Прямая
    # связь loop_start -> loop_end означает цикл без операций.
    for start, end in start_to_end.items():
        body = bodies.get(start, set())
        # Тело без самого начала и без границы цикла — это блоки
        # внутри. Если их нет, цикл ничего не делает.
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

    # --- 6. Изоляция тела цикла ---------------------------------------
    # Из тела можно выйти только через собственный loop_end. Перехода
    # на границу другого цикла здесь быть не может: всё, что лежит
    # внутри проверяемого тела (в том числе границы вложенных циклов),
    # уже покрыто условием `target in body`. Поэтому стрелка блока из
    # тела «a» к loop_end «b» — внешнего, соседнего или вложенного —
    # остаётся побегом.
    #
    # Раньше здесь стояла общая поблажка `target in loop_bounds`, и
    # блок из одного цикла мог безнаказанно вести к концу другого.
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
