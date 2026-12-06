"""Функции для создания тестовых схем."""


def node(i, t, label=None, **extra):
    data = {"label": i if label is None else label, **extra}
    return {"id": i, "type": t, "data": data}


def edge(i, s, t, label=None):
    result = {"id": i, "source": s, "target": t}
    if label is not None:
        result["label"] = label
    return result


def codes(errors):
    return {error["code"] for error in errors}


# минимальная корректная схема: начало → процесс → конец
def simple():
    return (
        [node("s", "start"), node("p", "process"), node("e", "end")],
        [edge("e1", "s", "p"), edge("e2", "p", "e")],
    )


# схема с циклом: start → init → ls → body → le → end
def loop(init="i = 0", body="i = i + 1", condition="i < 10", end_condition=""):
    ls = {"id": "ls", "type": "loop_start", "data": {"loopName": "L"}}
    le = {"id": "le", "type": "loop_end", "data": {"loopName": "L"}}
    if condition:
        ls["data"]["condition"] = condition
    if end_condition:
        le["data"]["condition"] = end_condition
    nodes = [
        node("s", "start"),
        node("init", "process", init),
        ls,
        node("body", "process", body),
        le,
        node("e", "end"),
    ]
    edges = [
        edge("a", "s", "init"),
        edge("b", "init", "ls"),
        edge("c", "ls", "body"),
        edge("d", "body", "le"),
        edge("f", "le", "e"),
    ]
    return nodes, edges
