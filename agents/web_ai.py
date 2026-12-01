"""Website-only AI calls. The free Groq plan gives EACH model its own daily token
allowance, so when one model hits its limit the website moves to the next one.
The experiment never uses this file: it always uses gpt-oss-120b (model1_baseline.MODEL)."""
import os, time
import openai
from agents.model1_baseline import MODEL, send

# main model first, then backups (each has its own free daily limit)
WEB_MODELS = os.environ.get("WEB_MODELS", f"{MODEL},openai/gpt-oss-20b,qwen/qwen3.8-27b").split(",")

class AllModelsBusy(Exception):
    pass

def send_web(prompt, schema):
    """Try each model in turn. Returns (answer, model name).
    Round 1: each model once. If some were only busy THIS MINUTE, wait 20s and try those again.
    Models whose DAILY limit is used up are skipped in round 2 (waiting would not help)."""
    errors, todo = {}, list(WEB_MODELS)
    for round_ in (1, 2):
        if round_ == 2:
            todo = [m for m in todo if "daily" not in errors[m]]
            if not todo:
                break
            time.sleep(20)
        for model in todo:
            # gpt-oss models "think" before answering; low effort uses far fewer tokens
            extra = {"reasoning_effort": "low"} if "gpt-oss" in model else {}
            try:
                return send(prompt, schema=schema, model=model, tries=1, **extra), model
            except (openai.AuthenticationError, openai.PermissionDeniedError):
                raise   # bad API key: no point trying other models
            except Exception as e:
                errors[model] = friendly(e)
    raise AllModelsBusy(" | ".join(f"{m.split('/')[-1]}: {why}" for m, why in errors.items()))

def friendly(e):
    """Turn a Groq error into a short sentence."""
    text = str(e)
    if "tokens per day" in text or "TPD" in text:
        return "daily free limit used up (resets within 24h)"
    if isinstance(e, openai.RateLimitError) or "429" in text:
        return "too many requests this minute"
    if isinstance(e, openai.NotFoundError):
        return "model not available"
    return f"{type(e).__name__}"
