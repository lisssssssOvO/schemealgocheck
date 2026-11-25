"""Общие константы и утилиты разбора узлов и рёбер.

Модуль не содержит проверок: здесь только типы блоков, коды ролей
терминаторов и функции, которые достают из узла/ребра нужные поля.
Все остальные модули пакета импортируют эти имена отсюда, поэтому
циклических импортов не возникает.
"""

from typing import Any

# Типы узлов, у которых проверяется степень участия в потоке.
# По ГОСТ 4.2.3 ветви могут сходиться, поэтому входов может быть
# несколько; выход же у линейного блока всегда один.
#
# «Границы цикла» (loop_start / loop_end) сюда не входят:
# для них отдельные проверки, общее правило степени к ним
# не применяется.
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


def _name_key(value: str) -> str:
    """Ключ для сравнения имён подпрограмм.

    Регистр и лишние пробелы не должны мешать сопоставлению: имя,
    набранное как «Sort» в границе и «sort» в предопределённом
    процессе, обозначает одну и ту же подпрограмму.
    """
    return " ".join(value.split()).casefold()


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
