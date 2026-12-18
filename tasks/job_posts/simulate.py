"""Simulated users for the job post task. Always labelled "simulated".

Posts are put together from parts, so the right summary is known. The held-out posts
were written separately.
"""

import random

# role: skills a post for it can name
ROLES = {
    "Cloud engineer": ["Azure", "Docker", "Ansible", "Bash", "networking"],
    "iOS developer": ["Swift", "SwiftUI", "Xcode", "REST APIs", "unit testing"],
    "Business analyst": ["Excel", "SQL", "Tableau", "process mapping", "interviews"],
    "Game programmer": ["Unity", "C#", "Blender", "shaders", "profiling"],
    "Data scientist": ["R", "pandas", "statistics", "A/B testing", "scikit-learn"],
    "Support engineer": ["Zendesk", "Linux", "log analysis", "Bash", "networking"],
    "Full-stack developer": ["Node.js", "Angular", "MongoDB", "Docker", "REST APIs"],
    "Product designer": ["Figma", "prototyping", "user interviews", "design systems", "HTML"],
    "Robotics engineer": ["ROS", "C++", "MATLAB", "control theory", "Linux"],
    "Site reliability engineer": ["Prometheus", "Grafana", "Helm", "Python", "incident response"],
}
LEVELS = {
    "intern": ["This is a {n}-month internship.", "We offer a paid internship with a mentor."],
    "junior": ["This is a junior role.", "Recent graduates are welcome in this junior position."],
    "mid": ["We expect about {n} years of experience at mid level.", "This is a mid-level role."],
    "senior": ["This is a senior role.", "As a senior colleague you will mentor others."],
    "not stated": [""],
}
# (sentence in the post, how a careful reader would name it)
RED_FLAGS = [
    ("The first month is an unpaid trial.", "unpaid trial month"),
    ("You must be reachable day and night.", "expected to be reachable at all times"),
    ("Candidates pay 300 euros for the starter kit.", "candidates have to pay"),
    ("We do not discuss salary until you have signed.", "salary hidden until signing"),
    ("Overtime is part of our culture and is not paid.", "unpaid overtime"),
    ("The last three people in this job left within months.", "high turnover"),
    ("We pay in exposure and future shares only.", "no real salary"),
]
OPENINGS = [
    "{company} is hiring a {role}.",
    "We are looking for a {role} to join {company}.",
    "{role} wanted at {company}.",
    "Join {company} as a {role}!",
]
COMPANIES = ["Brightwater", "Orbit Nine", "Fennel Systems", "Kestrel", "Maple Data", "Tidepool"]
SKILLS = [
    "You will work with {skills}.",
    "You know {skills}.",
    "Our tools are {skills}.",
    "Requirements: {skills}.",
]
PERKS = [
    "Pay is between {n}0k and {m}0k.",
    "You get 28 days of leave.",
    "You can work from home two days a week.",
    "The office is close to the station.",
    "",
]


def simulate(count: int, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    examples: dict[str, dict] = {}
    while len(examples) < count:
        role = rng.choice(list(ROLES))
        skills = rng.sample(ROLES[role], rng.randint(2, 4))
        level = rng.choice(list(LEVELS))
        flag = rng.choice(RED_FLAGS) if rng.random() < 0.45 else None
        n = rng.randint(3, 5)
        listed = f"{', '.join(skills[:-1])} and {skills[-1]}"
        middle = [
            rng.choice(LEVELS[level]).format(n=n),
            rng.choice(SKILLS).format(skills=listed),
            rng.choice(PERKS).format(n=n, m=n + 2),
            flag[0] if flag else "",
        ]
        rng.shuffle(middle)
        opening = rng.choice(OPENINGS).format(company=rng.choice(COMPANIES), role=role)
        post = " ".join(part for part in [opening, *middle] if part)
        examples[post] = {
            "input": post,
            "answer": (
                f"Role: {role}\nLevel: {level}\nSkills: {', '.join(skills)}\n"
                f"Red flags: {flag[1] if flag else 'none'}"
            ),
            "expected": {
                "role": role.replace("-", " "),
                "level": level,
                "skills": skills,
                "red_flag": flag is not None,
            },
        }
    return list(examples.values())
