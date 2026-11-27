import re

def norm(article):
    """'GDPR Art.15', 'gdpr art. 15 ' and 'GDPR Art. 15' all become 'gdprart.15'."""
    return re.sub(r"\s+", "", article).lower()

def score(ai_articles, correct_articles):
    ai = {norm(a) for a in ai_articles}
    correct = {norm(c) for c in correct_articles}
    hits = len(ai & correct)
    recall = hits / len(correct)
    precision = hits / len(ai) if ai else 0.0
    return recall, precision
