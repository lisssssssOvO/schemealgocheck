"""Проверки границ цикла (loop_start / loop_end) и их хелперы."""

import re
from typing import Any

from .common import (
    LOOP_END,
    LOOP_START,
    _error,
    _node_data_str,
)
from .graph_utils import _reachable_set, _reverse_graph
from .syntax import check_assignment, check_condition

# Служебные слова: не считаем их переменными в условии.
_KEYWORDS = frozenset({"and", "or", "not", "true", "false"})

# Имя переменной: начинается с буквы или подчёркивания, дальше буквы и цифры.
# Числа отдельно не матчатся, потому что не начинаются с [^\W\d].
_VARIABLE_RE = re.compile(r"[^\W\d]\w*", re.UNICODE)

# Оператор сравнения: подпись с ним можно считать условием цикла.
_CONDITION_OPERATOR_RE = re.compile(r"<=|>=|!=|==|[<>]")

# Математические операторы, без которых условие не имеет смысла.
# Допускаем одиночное «=» как в «i = 10», хотя для сравнения лучше «==».
_MATH_OPERATOR_RE = re.compile(r"<=|>=|!=|==|=|<|>")

# Переменная слева от сравнения: именно она должна меняться в теле.
_LOOP_VARIABLE_RE = re.compile(r"([^\W\d]\w*)\s*(?:<=|>=|!=|==|<|>)", re.UNICODE)

# Блоки ввода-вывода: могут задать переменную своим текстом.
_IO_TYPES = frozenset({"io", "data"})


# имя цикла из data
def _loop_name(node: Any) -> str:
    return _node_data_str(node, "loopName")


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


# условие цикла из data (с запасным вариантом из подписи, если она похожа на выражение)
def _loop_condition(node: Any, fallback_to_label: bool = False) -> str:
    condition = _node_data_str(node, "condition")
    if condition or not fallback_to_label:
        return condition

    label = _node_data_str(node, "label")
    # Подпись блока часто содержит просто его имя, поэтому берём её,
    # только если она похожа на условие (есть оператор сравнения).
    if _CONDITION_OPERATOR_RE.search(label):
        return label
    return ""


# есть ли в условии математический оператор
def _has_math_operator(condition: str) -> bool:
    return bool(_MATH_OPERATOR_RE.search(condition))


# имена переменных из выражения: "count < max and x > 0" -> count, max, x
def _condition_variables(condition: str) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for match in _VARIABLE_RE.finditer(condition):
        name = match.group(0)
        if name.lower() in _KEYWORDS:
            continue
        if name in seen:
            continue
        seen.add(name)
        names.append(name)
    return names


# переменные, которые обязаны меняться: слева от сравнения
def _loop_changed_variables(condition: str) -> list[str]:
    names: list[str] = []
    for match in _LOOP_VARIABLE_RE.finditer(condition):
        name = match.group(1)
        if name.lower() in _KEYWORDS:
            continue
        if name not in names:
            names.append(name)
    return names


def _assigns_variable(text: str, name: str) -> bool:
    """Есть ли в тексте присвоение или изменение указанной переменной."""
    n = re.escape(name)
    # Присвоение: x = ..., x := ... (но не x == y).
    if re.search(rf"(?<!\w){n}\s*:?=(?!=)", text):
        return True
    # Инкремент, декремент и составное присвоение: x++, --x, x += 1.
    if re.search(rf"(?<!\w){n}\s*(\+\+|--|[+\-*/]=)", text):
        return True
    if re.search(rf"(\+\+|--)\s*{n}(?!\w)", text):
        return True
    return False


def _mentions_variable(text: str, name: str) -> bool:
    """Упоминается ли имя переменной как отдельное слово."""
    return bool(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text))


# собирает тексты блоков до цикла и внутри тела
def _collect_block_texts(
    block_ids: set[str],
    node_types: dict[str, str | None],
    node_texts: dict[str, str],
) -> list[tuple[str, str | None, str]]:
    return [
        (node_id, node_types.get(node_id), node_texts.get(node_id, ""))
        for node_id in block_ids
    ]


# переменные условия, заданные до цикла
def _initialized_before(
    variables: list[str],
    before_ids: set[str],
    node_types: dict[str, str | None],
    node_texts: dict[str, str],
) -> set[str]:
    initialized: set[str] = set()

    for _node_id, node_type, text in _collect_block_texts(
        before_ids, node_types, node_texts
    ):
        if not text:
            continue
        for name in variables:
            if _assigns_variable(text, name):
                initialized.add(name)
            elif node_type in _IO_TYPES and _mentions_variable(text, name):
                # Ввод переменной в блоке данных тоже считается инициализацией.
                initialized.add(name)

    return initialized


# переменные условия, которые меняются в теле цикла
def _changed_inside(
    variables: list[str],
    body_ids: set[str],
    node_types: dict[str, str | None],
    node_texts: dict[str, str],
) -> set[str]:
    changed: set[str] = set()

    for _node_id, _node_type, text in _collect_block_texts(
        body_ids, node_types, node_texts
    ):
        if not text:
            continue
        for name in variables:
            if _assigns_variable(text, name):
                changed.add(name)

    return changed


# проверяет, что переменные условия заданы до цикла и меняются внутри
def _validate_loop_variables(
    errors: list[dict[str, Any]],
    start: str,
    end: str,
    condition: str,
    node_types: dict[str, str | None],
    node_texts: dict[str, str],
    adjacency: dict[str, list[str]],
    body: set[str],
    all_bodies: dict[str, set[str]],
) -> None:
    variables = _condition_variables(condition)
    if not variables:
        return

    # Всё, что достижимо до начала цикла. Для вложенного цикла предки
    # включают внешний цикл, поэтому идём по обратному графу до конца
    # и исключаем только узлы собственного тела — иначе блоки,
    # поднимающиеся выше внешней границы, потеряются.
    reverse = _reverse_graph(adjacency)
    before_ids = _reachable_set([start], reverse) - {start, end}
    before_ids -= body

    # Инициализация внутри внешнего цикла тоже годится: переменная будет
    # задана на первой итерации, до входа во вложенный цикл.
    initialized = _initialized_before(variables, before_ids, node_types, node_texts)
    changed = _changed_inside(variables, body, node_types, node_texts)

    # Инициализация может быть и внутри внешних циклов, содержащих этот.
    if len(initialized) < len(variables):
        outer_bodies: set[str] = set()
        for other_start, other_body in all_bodies.items():
            if other_start == start:
                continue
            if start in other_body:
                outer_bodies |= other_body
        outer_bodies -= body
        initialized |= _initialized_before(
            variables, outer_bodies, node_types, node_texts
        )

    for name in variables:
        if name not in initialized:
            errors.append(
                _error(
                    "loop_var_not_initialized",
                    f"Переменная «{name}» не задана до начала цикла",
                    start,
                )
            )

    # Меняться должны только переменные-счётчики (слева от сравнения).
    # Границы справа, например max в «count < max», достаточно задать.
    for name in _loop_changed_variables(condition):
        if name not in changed:
            errors.append(
                _error(
                    "loop_var_not_changed",
                    f"Переменная «{name}» не изменяется в теле цикла",
                    start,
                )
            )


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
    node_texts: dict[str, str] | None = None,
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
                    "loop_condition_invalid",
                    "Условие цикла не задано: напишите, например, i < 10",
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

    # Условие должно содержать оператор сравнения: «i b» условием не является.
    for start, end in start_to_end.items():
        for node_id in (start, end):
            condition = loop_conditions.get(node_id, "")
            if not condition:
                continue
            if not _has_math_operator(condition):
                errors.append(
                    _error(
                        "loop_condition_invalid",
                        f"Условие цикла «{condition}» не содержит оператора "
                        "сравнения. Напишите, например, i < 10",
                        node_id,
                    )
                )
                continue
            # Оператор есть, но выражение может быть оборвано: «i <».
            check_condition(errors, node_id, condition)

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

    # --- 7. Синтаксис присваиваний в блоках до цикла и в теле --------------
    if node_texts is None:
        return

    reported: set[str] = set()
    for start, end in start_to_end.items():
        body = bodies.get(start, set())
        # До цикла — предки начала, исключая тело (оно своё).
        reverse = _reverse_graph(adjacency)
        before_ids = _reachable_set([start], reverse) - {start, end} - body
        for node_id in before_ids | body:
            if node_id in reported:
                continue
            text = node_texts.get(node_id, "")
            if not text:
                continue
            # Проверяем только блоки, где вообще может быть присваивание.
            if not _MATH_OPERATOR_RE.search(text):
                continue
            check_assignment(errors, node_id, text)
            reported.add(node_id)

    # --- 8. Переменные условия: заданы до цикла и меняются в теле ----------

    for start, end in start_to_end.items():
        # Условие может быть задано на любой из двух границ пары.
        condition = loop_conditions.get(start, "") or loop_conditions.get(end, "")
        if not condition:
            continue
        # Без оператора сравнения это не условие: проверка переменных
        # смысла не имеет, ошибку уже выдала loop_condition_invalid.
        if not _has_math_operator(condition):
            continue
        body = bodies.get(start, set())
        if not body:
            continue

        _validate_loop_variables(
            errors,
            start,
            end,
            condition,
            node_types,
            node_texts,
            adjacency,
            body,
            bodies,
        )
