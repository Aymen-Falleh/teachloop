"""Build the prompt for a task. Kept free of PyTorch so the app stays small."""


def task_messages(task: dict, text: str, with_rules: bool) -> list[dict[str, str]]:
    """The long prompt has the rules and any corrected examples. The short one has neither."""
    system = task["instruction"]
    if with_rules and task["rules"]:
        system += "\n\nRules:\n" + "\n".join(f"- {rule}" for rule in task["rules"])
    shown = []
    for example in task.get("examples", []) if with_rules else []:
        shown.append({"role": "user", "content": example["input"]})
        shown.append({"role": "assistant", "content": example["chosen"]})
    return [{"role": "system", "content": system}, *shown, {"role": "user", "content": text}]
