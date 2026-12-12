"""Marking an answer against the answer key.

recall    = how many of the correct articles the AI found        (found correct / all correct)
precision = how many of the AI's articles were correct            (found correct / all the AI gave)
F1        = one number that is only high when BOTH are high       (2 x P x R / (P + R))
"""
import re


def clean(article):
    """'GDPR Art.15', 'gdpr art. 15 ' and 'GDPR Art. 15' all become 'gdprart.15', so they count as the same."""
    return re.sub(r"\s+", "", article).lower()


def score(ai_articles, correct_articles):
    """Return (recall, precision) for one answer."""
    ai = {clean(a) for a in ai_articles}
    correct = {clean(c) for c in correct_articles}
    hits = len(ai & correct)  # articles that are in both lists
    recall = hits / len(correct)
    precision = hits / len(ai) if ai else 0.0
    return recall, precision


def f1(recall, precision):
    if recall + precision == 0:
        return 0.0
    return 2 * recall * precision / (recall + precision)
