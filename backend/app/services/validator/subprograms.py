"""Проверки подпрограмм и ссылок на них из предопределённых процессов.

Подпрограмма — это два терминатора с одинаковым именем (любой текст,
кроме «Начало»/«Конец») и тело между ними. Предопределённый процесс
ссылается на подпрограмму по своей надписи.
"""

from typing import Any

from .common import _error
from .graph_utils import _reachable_set, _reverse_graph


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
