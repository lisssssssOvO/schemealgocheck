"""Общие константы и утилиты разбора узлов и рёбер."""

from typing import Any

SINGLE_IN_SINGLE_OUT_TYPES = frozenset(
    {
        "process",
        "io",
        "predefined",
        "data",
    }
)

# Допустимые пары подписей обычного решения.
# frozenset отсекает и одинаковые подписи («да»/«да»), и смешивание форматов.
DECISION_PAIRS = (
    frozenset({"да", "нет"}),
    frozenset({"1", "0"}),
)

START = "start"
END = "end"
DECISION = "decision"
DECISION_MULTI = "decision_multi"

LOOP_START = "loop_start"
LOOP_END = "loop_end"
LOOP_TYPES = frozenset({LOOP_START, LOOP_END})

TERMINATOR = "terminator"

SUBROUTINE = "subroutine"

PREDEFINED = "predefined"

# Соединитель — точка разрыва линии. Может сливать несколько входов
# или продолжать одну линию одним выходом.
CONNECTOR = "connector"

# Комментарий — визуальная аннотация, в потоке управления не участвует.
COMMENT = "comment"

INVALID_TERMINATOR = "invalid_terminator"

TERMINATOR_START_WORDS = ("начало", "start")
TERMINATOR_END_WORDS = ("конец", "end")

WHITE = 0
GRAY = 1
BLACK = 2


# собирает словарь ошибки
def _error(code: str, message: str, element_id: str | None = None) -> dict[str, Any]:
    return {"code": code, "message": message, "element_id": element_id}


# достаёт id узла строкой
def _node_id(node: Any) -> str | None:
    if not isinstance(node, dict):
        return None
    raw = node.get("id")
    if raw is None or raw == "":
        return None
    return str(raw)


# ищет тип блока по data и запасным полям
def _node_type(node: Any) -> str | None:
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


# достаёт подпись блока
def _node_text(node: Any) -> str:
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


# по тексту решает, начало это или конец
def _terminator_role(node: Any) -> str | None:
    text = _node_text(node).lower()
    if not text:
        return None

    if any(word in text for word in TERMINATOR_START_WORDS):
        return START
    if any(word in text for word in TERMINATOR_END_WORDS):
        return END
    return None


# достаёт строковое поле из data
def _node_data_str(node: Any, key: str) -> str:
    if not isinstance(node, dict):
        return ""
    data = node.get("data")
    if not isinstance(data, dict):
        return ""
    raw = data.get(key)
    if raw is None:
        return ""
    return str(raw).strip()


# нормализует имя для сравнения без регистра
def _name_key(value: str) -> str:
    return " ".join(value.split()).casefold()


# достаёт id ребра
def _edge_id(edge: dict[str, Any]) -> str | None:
    raw = edge.get("id")
    if raw is None or raw == "":
        return None
    return str(raw)


# достаёт source или target ребра
def _edge_end(edge: dict[str, Any], key: str) -> str | None:
    raw = edge.get(key)
    if raw is None or raw == "":
        return None
    return str(raw)


# достаёт подпись ребра
def _edge_label(edge: dict[str, Any]) -> str:
    raw = edge.get("label")
    if raw is None:
        data = edge.get("data")
        if isinstance(data, dict):
            raw = data.get("label")
    if raw is None:
        return ""
    return str(raw).strip()
