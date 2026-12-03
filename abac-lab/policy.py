"""Права зависят от роли, вида работ, района и статуса заявки."""
WORK_TYPES = {"plumbing": "Сантехника", "electrical": "Электрика"}
DISTRICTS = {"central": "Центральный", "north": "Северный", "south": "Южный"}
STATUSES = {"created": "Создана", "in_progress": "В работе",
            "completed": "Выполнена", "confirmed": "Подтверждена"}
def operand_value(operand, user, row):
    if not isinstance(operand, dict) or len(operand) != 1:
        return None
    source, name = next(iter(operand.items()))
    if source == "value":
        return name
    if source not in ("subject", "object") or not isinstance(name, str):
        return None
    data = user if source == "subject" else row
    attributes = data.get("attributes", {})
    return data.get(name, attributes.get(name))


def matches(condition, user, row):
    if not isinstance(condition, dict) or set(condition) != {"left", "op", "right"}:
        return False
    left = operand_value(condition["left"], user, row)
    right = operand_value(condition["right"], user, row)
    if left is None or right is None or type(left) not in (str, int, bool):
        return False
    if condition["op"] == "eq":
        return type(left) is type(right) and left == right
    if condition["op"] == "in" and isinstance(right, list):
        return any(type(left) is type(value) and left == value for value in right)
    return False


def can_access(user, row, action, rules):
    if not isinstance(user, dict) or not user or not isinstance(row, dict):
        return False
    for rule in rules:
        conditions = rule.get("conditions")
        if (rule.get("enabled") is True and rule.get("action") == action
                and isinstance(conditions, list) and conditions
                and all(matches(condition, user, row) for condition in conditions)):
            return True
    return False


def allowed_statuses(user, row, rules):
    if not can_access(user, row, "view", rules):
        return []
    return [status for status in ("in_progress", "completed", "confirmed")
            if can_access(user, row, status, rules)]
