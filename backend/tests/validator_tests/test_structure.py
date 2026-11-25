"""Структурные проверки схемы.

Дубликаты id, блоки «начало»/«конец», степень участия в
потоке (``node_degree``), входы и подписи ветвей блока
«решение», соединитель и линейные фигуры.
"""

from app.services.validator import validate_schema
from .conftest import node, edge, codes


def test_branch_directly_from_decision() -> None:
    """Ветвление напрямую от блока, без служебных маркеров.

    Пользователь тянет несколько стрелок из одного блока: у decision
    это две подписанные ветви. Все узлы должны быть достижимы.
    """
    nodes = [
        node("start", "start"),
        node("a", "process"),
        node("d", "decision"),
        node("b", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "a"),
        edge("e2", "a", "d"),
        edge("e3", "d", "b", "да"),
        edge("e4", "d", "end2", "нет"),
        edge("e5", "b", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"схема с прямым ветвлением должна проходить: {errors}"


def test_decision_with_three_branches() -> None:
    """Из решения можно провести больше двух стрелок — все подписанные."""
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("end1", "end"),
        node("end2", "end"),
        node("end3", "end"),
    ]
    edges = [
        edge("e1", "start", "d"),
        edge("e2", "d", "end1", "да"),
        edge("e3", "d", "end2", "нет"),
        edge("e4", "d", "end3", "ошибка"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"три подписанные ветви корректны: {errors}"


def test_missing_start() -> None:
    """Без блока «начало» схема некорректна."""
    nodes = [node("p1", "process"), node("end1", "end")]
    edges = [edge("e1", "p1", "end1")]

    errors = validate_schema(nodes, edges)

    assert "start_missing" in codes(errors)
    assert errors[0]["element_id"] is None


def test_missing_end() -> None:
    """Без блока «конец» схема некорректна."""
    nodes = [node("start", "start"), node("p1", "process")]
    edges = [edge("e1", "start", "p1")]

    errors = validate_schema(nodes, edges)

    assert "end_missing" in codes(errors)


def test_decision_requires_labelled_branches() -> None:
    """У решения минимум две ветви, и каждая подписана."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2"),  # подписи нет
    ]

    errors = validate_schema(nodes, edges)

    label_errors = [
        error for error in errors if error["code"] == "decision_label_missing"
    ]
    assert len(label_errors) == 1
    assert label_errors[0]["element_id"] == "e3"

    # Пустая строка как подпись тоже не считается подписью.
    edges[2]["label"] = "   "
    errors = validate_schema(nodes, edges)
    assert "decision_label_missing" in codes(errors)

    # Одной исходящей ветви мало.
    single = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
    ]
    single_edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
    ]

    errors = validate_schema(single, single_edges)

    # Нехватка выходов у решения теперь приходит кодом node_degree:
    # степень проверяется общим правилом, текст касается выходов.
    degree_errors = [e for e in errors if e["code"] == "node_degree"]
    assert len(degree_errors) == 1, errors
    assert degree_errors[0]["element_id"] == "d1", degree_errors
    assert "исходящих" in degree_errors[0]["message"], degree_errors[0]


def test_all_linear_shapes_have_single_in_out() -> None:
    """Фигуры «Данные», «Предопределённый процесс», ввод-вывод
    участвуют в потоке как «1 вход, 1 выход».

    Границы цикла (loop_start / loop_end) сюда не входят: у них свои
    проверки парности и изоляции, а степень проверяется отдельно.
    Соединитель тоже не проверяется — символ не используется.
    """
    new_types = ["data", "io"]

    for node_type in new_types:
        nodes = [
            node("start", "start"),
            node("n1", node_type),
            node("end1", "end"),
        ]
        edges = [
            edge("e1", "start", "n1"),
            edge("e2", "n1", "end1"),
        ]

        errors = validate_schema(nodes, edges)

        assert errors == [], f"тип {node_type} не должен давать ошибок: {errors}"


def test_connector_is_not_checked() -> None:
    """Соединитель не проверяется: ни степень, ни достижимость.

    Символ не используется в текущей версии приложения. Если он
    остался в старой схеме, валидатор не должен ни ругаться на
    степени входа/выхода, ни считать его «островом».
    """
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        node("c1", "connector"),  # изолированный соединитель
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"соединитель не должен давать ошибок: {errors}"
    assert "node_degree" not in codes(errors)
    assert "unreachable_node" not in codes(errors)


def test_connector_with_wrong_degree_is_ignored() -> None:
    """К соединителю не применяется правило степени входа/выхода.

    У соединителя намеренно два входа — это не должно давать ошибку
    node_degree именно для него. (Ошибки соседних блоков законны:
    у process «a» два выхода, и это настоящая ошибка схемы.)
    """
    nodes = [
        node("start", "start"),
        node("a", "process"),
        node("c1", "connector"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "a"),
        edge("e2", "a", "c1"),
        edge("e3", "a", "c1"),  # два входа в соединитель
        edge("e4", "c1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert not any(e["element_id"] == "c1" for e in degree), degree


def test_connector_in_chain_does_not_break_flow() -> None:
    """Соединитель в середине цепочки не разрывает поток.

    start -> connector -> end должен проходить: соединитель остаётся
    участником графа, иначе end стал бы недостижим.
    """
    nodes = [
        node("start", "start"),
        node("c1", "connector"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "c1"),
        edge("e2", "c1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"соединитель в цепочке не должен ломать поток: {errors}"


def test_new_shape_without_connection_is_an_error() -> None:
    """Фигура без связей нарушает правило «1 вход, 1 выход»."""
    nodes = [
        node("start", "start"),
        node("data1", "data"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    codes_set = codes(errors)
    assert "node_degree" in codes_set, f"получено: {codes_set}"
    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "data1" for e in degree), degree


def test_process_without_input_is_still_an_error() -> None:
    """Отсутствие входа по-прежнему ошибка: правило требует >= 1."""
    nodes = [
        node("start", "start"),
        node("orphan", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "end"),
        edge("e2", "orphan", "end"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "orphan" for e in degree), errors


def test_process_with_two_outputs_is_still_an_error() -> None:
    """Два выхода у линейного блока — ошибка (выход всегда один)."""
    nodes = [
        node("start", "start"),
        node("p", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "p"),
        edge("e2", "p", "end1"),
        edge("e3", "p", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "p" for e in degree), errors


def test_duplicate_id_is_reported() -> None:
    """Два узла с одинаковым id — ошибка duplicate_id."""
    nodes = [
        node("start", "start"),
        node("dup", "process"),
        node("dup", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "dup"),
        edge("e2", "dup", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "duplicate_id" in codes(errors), errors
    duplicate = [e for e in errors if e["code"] == "duplicate_id"]
    assert duplicate[0]["element_id"] == "dup", duplicate


def test_duplicate_id_is_reported_once_per_repeat() -> None:
    """Три узла с одним id дают две ошибки — по одной на повтор."""
    nodes = [
        node("start", "start"),
        node("x", "process"),
        node("x", "process"),
        node("x", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "x"),
        edge("e2", "x", "end"),
    ]

    errors = validate_schema(nodes, edges)

    duplicates = [e for e in errors if e["code"] == "duplicate_id"]
    assert len(duplicates) == 2, duplicates


def test_unique_ids_do_not_trigger_duplicate() -> None:
    """Корректная схема не даёт duplicate_id."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "duplicate_id" not in codes(errors), errors


def test_decision_with_one_output_reports_node_degree() -> None:
    """У решения один выход — ошибка node_degree про выходы."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert len(degree) == 1, errors
    assert degree[0]["element_id"] == "d1"
    assert "исходящ" in degree[0]["message"], degree[0]["message"]


def test_decision_with_three_outputs_is_valid() -> None:
    """Три подписанные ветви у решения — корректно."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
        node("end3", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2", "нет"),
        edge("e4", "d1", "end3", "иначе"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"три ветви допустимы: {errors}"


def test_node_degree_message_mentions_outputs_only() -> None:
    """Текст node_degree касается только выходов."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "p1", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert degree, errors
    message = degree[0]["message"]
    assert "исходящ" in message, message
    # Про количество входов текст больше не говорит.
    assert "и 1" not in message, message


def test_missing_input_reports_node_degree() -> None:
    """Блок без входов по-прежнему ошибка."""
    nodes = [
        node("start", "start"),
        node("orphan", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "end1"),
        edge("e2", "orphan", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "orphan" for e in degree), errors
