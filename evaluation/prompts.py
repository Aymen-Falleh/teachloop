"""Build the prompt for a task. Kept free of PyTorch so the app stays small."""


def task_messages(task: dict, text: str, with_rules: bool) -> list[dict[str, str]]:
    """The prompt for a task. With rules is the long prompt, without is the short one."""
    system = task["instruction"]
    if with_rules and task["rules"]:
        system += "\n\nRules:\n" + "\n".join(f"- {rule}" for rule in task["rules"])
    return [{"role": "system", "content": system}, {"role": "user", "content": text}]
