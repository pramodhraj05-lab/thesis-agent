"""Talking to the AI model.

We use Groq: a cloud service that runs open AI models fast and cheap.
Groq works like the OpenAI service, so we can use the normal `openai` Python library.
Your key is kept in the .env file as GROQ_API_KEY (never put it in the code).
"""
import json
import os
import time

import openai
from dotenv import load_dotenv

load_dotenv()  # read GROQ_API_KEY from the .env file

client = openai.OpenAI(
    api_key=os.environ.get("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
    timeout=120,  # give up on one request after 2 minutes
)

# The model used for the whole experiment.
MODEL = "openai/gpt-oss-120b"

# The website tries these in order. If one model is busy, it moves to the next one.
WEB_MODELS = [MODEL, "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]


class ToolCallError(Exception):
    """Groq said no to a tool call (for example the AI asked for a tool that does not exist)."""


class AllModelsBusy(Exception):
    """Every website model failed (busy or out of free tokens)."""


class Usage:
    """Counts what one run cost: AI calls, tokens, tool calls, plus a log of the steps (trace)."""

    def __init__(self):
        self.calls = 0
        self.tokens_in = 0
        self.tokens_out = 0
        self.tool_calls = 0
        self.trace = []  # easy-to-read lines like "RAG: retrieved [...]"

    def count(self, reply):
        self.calls += 1
        if reply.usage:
            self.tokens_in += reply.usage.prompt_tokens
            self.tokens_out += reply.usage.completion_tokens


def ask(messages, usage, model=MODEL, json_mode=True, tools=None, tries=5, **extra):
    """Send messages to the AI and return its reply message.

    temperature=0 means: always pick the most likely answer (as stable as possible).
    If something goes wrong (busy server, bad network) we wait and try again:
    15s, 30s, 60s, 120s. After `tries` failed tries we give up and show the error.
    """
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
            # wrong key or wrong model name: trying again will not help
            if isinstance(error, (openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError)):
                raise
            # a bad tool call: the MCP agent deals with this itself
            if isinstance(error, openai.BadRequestError) and "tool" in str(error).lower():
                raise ToolCallError(str(error)) from error
            if attempt == tries:
                raise
            wait = 15 * 2 ** (attempt - 1)
            print(f"    try {attempt} failed ({type(error).__name__}: {str(error)[:120]}), waiting {wait}s...")
            time.sleep(wait)


def read_json(text, *keys):
    """Turn the AI's JSON text into a Python dict and check that the keys we need are there."""
    data = json.loads(text)
    for key in keys:
        if key not in data:
            raise ValueError(f"The AI answer has no '{key}'")
    return data


def web_settings(model):
    """gpt-oss models 'think' before they answer. 'low' thinking uses far fewer tokens on the website."""
    return {"reasoning_effort": "low"} if "gpt-oss" in model else {}


def ask_web(prompt, *keys):
    """Website only: try each model once. Returns (answer dict, model name).

    If a model was only busy for this minute, wait 20 seconds and try it one more time.
    If a model used up its daily free limit, skip it (waiting will not help).
    """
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
                raise  # bad API key: no point trying other models
            except Exception as error:
                errors[model] = short_error(error)
    raise AllModelsBusy(" | ".join(f"{m.split('/')[-1]}: {why}" for m, why in errors.items()))


def short_error(error):
    """Turn a Groq error into a short, plain sentence for the website."""
    text = str(error)
    if "tokens per day" in text or "TPD" in text:
        return "daily free limit used up (resets within 24h)"
    if isinstance(error, openai.RateLimitError) or "429" in text:
        return "too many requests this minute"
    if isinstance(error, openai.NotFoundError):
        return "model not available"
    return type(error).__name__
