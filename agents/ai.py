import json
import os
import time

import openai
from dotenv import load_dotenv

load_dotenv()

client = openai.OpenAI(
    api_key=os.environ.get("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
    timeout=120,
)

MODEL = "openai/gpt-oss-120b"

WEB_MODELS = [MODEL, "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]


class ToolCallError(Exception):
    pass


class AllModelsBusy(Exception):
    pass


class Usage:
    def __init__(self):
        self.calls = 0
        self.tokens_in = 0
        self.tokens_out = 0
        self.tool_calls = 0
        self.trace = []

    def count(self, reply):
        self.calls += 1
        if reply.usage:
            self.tokens_in += reply.usage.prompt_tokens
            self.tokens_out += reply.usage.completion_tokens


def ask(messages, usage, model=MODEL, json_mode=True, tools=None, tries=5, **extra):
    settings = {"model": model, "messages": messages, "temperature": 0, **extra}
    if json_mode:
        settings["response_format"] = {"type": "json_object"}
    if tools:
        settings["tools"] = tools

    for attempt in range(1, tries + 1):
        try:
            reply = client.chat.completions.create(**settings)
            usage.count(reply)
            return reply.choices[0].message
        except Exception as error:
            if isinstance(error, (openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError)):
                raise
            if isinstance(error, openai.BadRequestError) and "tool" in str(error).lower():
                raise ToolCallError(str(error)) from error
            if attempt == tries:
                raise
            wait = 15 * 2 ** (attempt - 1)
            print(f"    try {attempt} failed ({type(error).__name__}: {str(error)[:120]}), waiting {wait}s...")
            time.sleep(wait)


def read_json(text, *keys):
    data = json.loads(text)
    for key in keys:
        if key not in data:
            raise ValueError(f"The AI answer has no '{key}'")
    return data


def web_settings(model):
    return {"reasoning_effort": "low"} if "gpt-oss" in model else {}


def ask_web(prompt, *keys):
    errors = {}
    to_try = list(WEB_MODELS)
    for round_number in (1, 2):
        if round_number == 2:
            to_try = [m for m in to_try if "daily" not in errors[m]]
            if not to_try:
                break
            time.sleep(20)
        for model in to_try:
            try:
                message = ask([{"role": "user", "content": prompt}], Usage(), model=model, tries=1, **web_settings(model))
                return read_json(message.content, *keys), model
            except (openai.AuthenticationError, openai.PermissionDeniedError):
                raise
            except Exception as error:
                errors[model] = short_error(error)
    raise AllModelsBusy(" | ".join(f"{m.split('/')[-1]}: {why}" for m, why in errors.items()))


def short_error(error):
    text = str(error)
    if "tokens per day" in text or "TPD" in text:
        return "daily free limit used up (resets within 24h)"
    if isinstance(error, openai.RateLimitError) or "429" in text:
        return "too many requests this minute"
    if isinstance(error, openai.NotFoundError):
        return "model not available"
    return type(error).__name__
