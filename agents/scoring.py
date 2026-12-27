import re


def clean(article):
    return re.sub(r"\s+", "", article).lower()


def score(ai_articles, correct_articles):
    ai = {clean(a) for a in ai_articles}
    correct = {clean(c) for c in correct_articles}
    hits = len(ai & correct)
    recall = hits / len(correct)
    precision = hits / len(ai) if ai else 0.0
    return recall, precision


def f1(recall, precision):
    if recall + precision == 0:
        return 0.0
    return 2 * recall * precision / (recall + precision)
