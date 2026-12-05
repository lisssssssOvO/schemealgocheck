"""Проверки подпрограмм и ссылок на них из предопределённых процессов."""

from typing import Any

from .common import _error
from .graph_utils import _reachable_set, _reverse_graph


# раскладывает границы подпрограмм по именам
def _subroutine_bounds(
    subroutine_names: dict[str, list[str]],
) -> tuple[
    dict[str, tuple[str, str]],
    list[tuple[str, str]],
    dict[str, list[str]],
]:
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


# тело подпрограммы между её границами
def _subroutine_bodies(
    pairs: dict[str, tuple[str, str]],
    adjacency: dict[str, list[str]],
) -> dict[str, set[str]]:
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


# проверки подпрограмм и ссылок на них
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
    pairs, singles, duplicates = _subroutine_bounds(subroutine_names)
    bodies = _subroutine_bodies(pairs, adjacency)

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

    for node_id, ref_key in predefined_refs.items():
        if node_id not in checked_ids:
            continue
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

    # Обратная проверка: объявленные подпрограммы должны кем-то вызываться.
    # Считаем только полноценные пары границ: одиночные и дубли уже
    # получили свои ошибки выше.
    called = set(predefined_refs.values())
    for name, (first, second) in pairs.items():
        if name in called:
            continue

        anchor = first if first in checked_ids else second
        if anchor not in checked_ids:
            continue

        errors.append(
            _error(
                "subprogram_unused",
                "Подпрограмма «"
                + subroutine_display.get(name, name)
                + "» объявлена, но нигде не вызывается "
                "(нет блока «Предопределённый процесс»).",
                anchor,
            )
        )

    return owned
