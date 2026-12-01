"""The full architecture with 3 on/off switches (the thesis experiment, 2 x 2 x 2 = 8 configurations).

  RAG   on: the 5 closest law articles are found and put into the prompt
  MCP   on: the agent discovers tools from the MCP server at runtime and decides itself
            which articles to list or read (off = no tools at all)
  MULTI on: two agents work in a chain:
              1. requirements agent: scenario -> security requirements
              2. compliance agent:   requirements -> law articles
            (off = one agent does both, the baseline)

With all switches off, the prompt and the model call are exactly the baseline
(model1_baseline.py), so the earlier RAG on/off results stay comparable.
"""
import asyncio, json, sys, time
import openai
from pydantic import BaseModel
from agents.model1_baseline import JSON_FORMAT, MODEL, Answer, build_prompt, client, search_laws

MAX_TOOL_ROUNDS = 6   # an agent may use tools at most 6 times, then must answer

class Requirements(BaseModel):
    requirements: list[str]

class Articles(BaseModel):
    articles: list[str]

REQ_PROMPT = """You are a security requirements analyst for a hospital.
Read the scenario and list the security requirements needed. Do not name laws or articles.

Scenario: {scenario}

Reply with JSON only, in exactly this shape: {{"requirements": ["..."]}}"""

MAP_PROMPT = """You are an EU compliance expert for a hospital.
A security analyst found the requirements below for this scenario. List the EU law articles that require them,
from GDPR, NIS2 and the EU AI Act.
Only list articles whose text directly requires the security measure. Do not list articles that are only loosely related.
Write each article in this exact format: "GDPR Art. <number>", "NIS2 Art. <number>", "AI Act Art. <number>".

Scenario: {scenario}

Security requirements:
{requirements}"""

MAP_JSON = '\n\nReply with JSON only, in exactly this shape: {"articles": ["..."]}'

TOOLS_HINT = ("\n\nYou have tools that read the official law text. Use them to find and check the right articles "
              "before you answer. When you are done, give only the final JSON answer.")

class Stats:
    """What one run cost: model calls, tokens, tool calls, seconds, plus a readable trace."""
    def __init__(self):
        self.calls = self.tokens_in = self.tokens_out = self.tool_calls = 0
        self.trace = []

    def add(self, reply):
        self.calls += 1
        if reply.usage:
            self.tokens_in += reply.usage.prompt_tokens
            self.tokens_out += reply.usage.completion_tokens

def chat(messages, stats, model, json_mode=True, tools=None, tries=5, **extra):
    """One call to the model, with the same retry rule as the baseline. Returns the message."""
    kwargs = dict(model=model, messages=messages, temperature=0, **extra)
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    if tools:
        kwargs["tools"] = tools
    for attempt in range(tries):
        try:
            reply = client.chat.completions.create(**kwargs)
            stats.add(reply)
            return reply.choices[0].message
        except (openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError):
            raise
        except openai.BadRequestError as e:
            if "tool" in str(e).lower():
                raise ToolCallError(str(e)) from e   # the agent handles this (see tool_loop)
            if attempt + 1 == tries:
                raise
            wait = 15 * 2 ** attempt
            print(f"    attempt {attempt + 1} failed ({type(e).__name__}: {str(e)[:120]}), retrying in {wait}s...")
            time.sleep(wait)
        except Exception as e:
            if attempt + 1 == tries:
                raise
            wait = 15 * 2 ** attempt
            print(f"    attempt {attempt + 1} failed ({type(e).__name__}: {str(e)[:120]}), retrying in {wait}s...")
            time.sleep(wait)

def ask_json(prompt, schema, stats, model, use_mcp, **extra):
    """Ask one agent. With MCP on, it may call tools first. Returns a validated schema object."""
    messages = [{"role": "user", "content": prompt + (TOOLS_HINT if use_mcp else "")}]
    if use_mcp:
        content = asyncio.run(tool_loop(messages, stats, model, **extra))
        try:
            return schema.model_validate_json(content)
        except Exception:   # tools used but final text was not clean JSON: ask once more for JSON only
            return schema.model_validate_json(final_answer(messages, stats, model, **extra))
    msg = chat(messages, stats, model, **extra)
    return schema.model_validate_json(msg.content)

class ToolCallError(Exception):
    """The provider rejected a tool call (unknown tool, or a tool call when tools were not allowed)."""

def final_answer(messages, stats, model, **extra):
    """Ask for the final JSON answer WITHOUT tools. The tool conversation is turned into plain text first,
    because some providers reject tool messages in a request that has no tools."""
    notes = []
    for m in messages[1:]:
        if m["role"] == "tool":
            notes.append("Tool result:\n" + m["content"][:3000])
        elif m["role"] == "assistant" and m.get("tool_calls"):
            notes.append("You called: " + ", ".join(f'{c["function"]["name"]}({c["function"]["arguments"]})'
                                                  for c in m["tool_calls"]))
        elif m.get("content"):
            notes.append(m["content"])
    text = (messages[0]["content"] + "\n\nWhat you found with the tools:\n" + "\n\n".join(notes)
            + "\n\nDo not call any tools. Give only the final JSON answer now.")
    return chat([{"role": "user", "content": text}], stats, model, **extra).content

def mcp_params():
    from mcp import StdioServerParameters
    return StdioServerParameters(command=sys.executable, args=["-m", "mcp_servers.compliance_tools"], cwd=".")

async def tool_loop(messages, stats, model, **extra):
    """MCP on: connect to the MCP server, DISCOVER its tools, let the model call them."""
    from mcp import Client
    async with Client(mcp_params()) as mcp:
        found = (await mcp.list_tools()).tools                       # tool discovery at runtime
        tools = [{"type": "function", "function": {"name": t.name, "description": t.description,
                                                   "parameters": t.input_schema}} for t in found]
        stats.trace.append(f"MCP: discovered tools {[t.name for t in found]}")
        for _ in range(MAX_TOOL_ROUNDS):
            try:
                msg = chat(messages, stats, model, json_mode=False, tools=tools, **extra)
            except ToolCallError as e:   # e.g. it called a tool that does not exist
                stats.trace.append(f"Invalid tool call rejected ({str(e)[:80]}): asked for the final answer")
                return final_answer(messages, stats, model, **extra)
            if not msg.tool_calls:
                return msg.content or ""
            messages.append({"role": "assistant", "content": msg.content or "",
                             "tool_calls": [{"id": c.id, "type": "function",
                                             "function": {"name": c.function.name, "arguments": c.function.arguments}}
                                            for c in msg.tool_calls]})
            for call in msg.tool_calls:
                try:
                    args = json.loads(call.function.arguments or "{}")
                    result = await mcp.call_tool(call.function.name, args)
                    text = "".join(getattr(c, "text", "") for c in result.content)
                except Exception as e:
                    text = f"Tool error: {e}"
                stats.tool_calls += 1
                stats.trace.append(f"MCP: {call.function.name}({call.function.arguments})")
                messages.append({"role": "tool", "tool_call_id": call.id, "content": text[:4000]})
        stats.trace.append("Tool limit reached: asked for the final answer")
        return final_answer(messages, stats, model, **extra)

def run(scenario, rag=False, mcp=False, multi=False, model=MODEL, **extra):
    """Run one scenario through one configuration. Returns (Answer, Stats, seconds)."""
    stats, start = Stats(), time.time()
    if not multi:
        prompt, found = build_prompt(scenario, rag)                   # identical to the baseline
        if rag:
            stats.trace.append(f"RAG: retrieved {found}")
        answer = ask_json(prompt, Answer, stats, model, mcp, **extra)
    else:
        reqs = ask_json(REQ_PROMPT.format(scenario=scenario), Requirements, stats, model, False, **extra)
        stats.trace.append(f"Agent 1 (requirements): {len(reqs.requirements)} requirements")
        prompt = MAP_PROMPT.format(scenario=scenario, requirements="\n".join(f"- {r}" for r in reqs.requirements))
        if rag:
            law_text, found = search_laws(scenario)                   # same search as the single agent
            prompt += "\n\nRelevant law text:\n" + law_text
            stats.trace.append(f"RAG: retrieved {found}")
        arts = ask_json(prompt + MAP_JSON, Articles, stats, model, mcp, **extra)
        stats.trace.append(f"Agent 2 (compliance): {len(arts.articles)} articles")
        answer = Answer(requirements=reqs.requirements, articles=arts.articles)
    return answer, stats, time.time() - start

def config_name(rag, mcp, multi):
    return f"rag{int(rag)}_mcp{int(mcp)}_multi{int(multi)}"

CONFIGS = [(r, m, a) for r in (0, 1) for m in (0, 1) for a in (0, 1)]
