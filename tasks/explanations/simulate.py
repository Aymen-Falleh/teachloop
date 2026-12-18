"""Questions for the explanations task.

Templates cannot write good explanations, so these examples have no answer. A larger
teacher model plays the user and writes them, see `evaluation/simulated_user.py`.
"""

import random

# concept: words that an explanation of it should contain
CONCEPTS = {
    "a variable": ["value", "name"],
    "a loop": ["repeat", "again"],
    "a function": ["input", "task", "code"],
    "an array": ["list", "order"],
    "a linked list": ["next", "link"],
    "a stack": ["last", "top"],
    "a queue": ["first", "line"],
    "a binary search": ["half", "middle"],
    "a web server": ["request", "page"],
    "a web browser": ["page", "website"],
    "a cookie on a website": ["remember", "store"],
    "an IP address": ["address"],
    "a router": ["network", "device"],
    "bandwidth": ["data", "amount"],
    "a VPN": ["private", "network"],
    "two-factor authentication": ["password", "second"],
    "a password manager": ["password"],
    "phishing": ["trick", "fake"],
    "a computer virus": ["spread", "harm"],
    "a backup": ["copy", "copies"],
    "cloud storage": ["internet", "files"],
    "a virtual machine": ["computer"],
    "a database": ["data", "information"],
    "a SQL join": ["table"],
    "a database transaction": ["all", "together"],
    "a primary key": ["unique"],
    "a unit test": ["check", "test"],
    "debugging": ["problem", "mistake", "error"],
    "refactoring": ["code"],
    "an algorithm": ["steps", "instructions"],
    "big O notation": ["grow", "time"],
    "object-oriented programming": ["object"],
    "inheritance in programming": ["class", "parent"],
    "an interface in programming": ["promise", "contract", "how"],
    "open source software": ["anyone", "free"],
    "a software library": ["code", "ready"],
    "a framework": ["structure", "build"],
    "a microservice": ["small", "service"],
    "a message queue": ["message"],
    "a webhook": ["notif", "message", "event"],
    "JSON": ["data", "format"],
    "an error message": ["wrong", "problem"],
    "a thread in a program": ["same time", "task"],
    "a deadlock": ["wait"],
    "garbage collection in programming": ["memory"],
    "RAM": ["memory", "short"],
    "a hard drive": ["store", "keep"],
    "a CPU": ["instructions", "brain", "work"],
    "a graphics card": ["image", "picture"],
    "a pixel": ["dot", "image", "screen"],
    "file compression": ["smaller", "space"],
    "a checksum": ["check", "file"],
    "a digital signature": ["sign"],
    "a decision tree": ["question", "choice"],
    "training data": ["learn", "example"],
    "reinforcement learning": ["reward"],
    "a recommendation system": ["like", "suggest"],
    "speech recognition": ["word", "sound"],
    "a chatbot": ["question", "talk", "answer"],
    "a spam filter": ["email"],
    "bias in machine learning": ["data", "unfair"],
    "a confusion matrix": ["right", "wrong", "correct"],
    "clustering": ["group"],
    "a regression model": ["predict"],
    "responsive web design": ["screen"],
    "accessibility on a website": ["everyone", "people"],
    "a pull request": ["change", "review"],
    "continuous integration": ["test", "check"],
    "a log file": ["record", "what happened"],
    "a command line": ["type", "command"],
}
QUESTIONS = ["What is {concept}?", "Explain {concept} to me.", "Why does {concept} matter?"]


def simulate(count: int, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    examples = [
        {"input": question.format(concept=concept), "expected": {"topic": words}}
        for concept, words in CONCEPTS.items()
        for question in QUESTIONS
    ]
    rng.shuffle(examples)
    return examples[:count]
