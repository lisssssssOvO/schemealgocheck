"""Общие хелперы тестов валидатора."""


def node(node_id: str, node_type: str, label: str | None = None) -> dict:
    return {
        "id": node_id,
        "type": node_type,
        "data": {"label": node_id if label is None else label},
    }


def edge(edge_id: str, source: str, target: str, label: str | None = None) -> dict:
    result = {"id": edge_id, "source": source, "target": target}
    if label is not None:
        result["label"] = label
    return result


def terminator(node_id: str, text: str) -> dict:
    return {"id": node_id, "type": "terminator", "data": {"label": text}}


def codes(errors: list[dict]) -> set[str]:
    return {error["code"] for error in errors}
