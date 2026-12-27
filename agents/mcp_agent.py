import asyncio
import json
import sys

from mcp import Client, StdioServerParameters

from agents.ai import ToolCallError, ask, read_json

MAX_TOOL_ROUNDS = 6


def ask_with_tools(prompt, keys, usage, model, **extra):
    messages = [{"role": "user", "content": prompt}]
    text = asyncio.run(tool_loop(messages, usage, model, **extra))
    try:
        return read_json(text, *keys)
    except Exception:
        return read_json(final_answer(messages, usage, model, **extra), *keys)


async def tool_loop(messages, usage, model, **extra):
    server = StdioServerParameters(command=sys.executable, args=["-m", "mcp_servers.compliance_tools"], cwd=".")
    async with Client(server) as mcp:
        found = (await mcp.list_tools()).tools
        tools = [{"type": "function",
                  "function": {"name": t.name, "description": t.description, "parameters": t.input_schema}}
                 for t in found]
        usage.trace.append(f"MCP: discovered tools {[t.name for t in found]}")

        for _ in range(MAX_TOOL_ROUNDS):
            try:
                message = ask(messages, usage, model=model, json_mode=False, tools=tools, **extra)
            except ToolCallError as error:
                usage.trace.append(f"Invalid tool call rejected ({str(error)[:80]}): asked for the final answer")
                return final_answer(messages, usage, model, **extra)

            if not message.tool_calls:
                return message.content or ""

            messages.append(tool_request(message))
            for call in message.tool_calls:
                result = await run_tool(mcp, call)
                usage.tool_calls += 1
                usage.trace.append(f"MCP: {call.function.name}({call.function.arguments})")
                messages.append({"role": "tool", "tool_call_id": call.id, "content": result[:4000]})

        usage.trace.append("Tool limit reached: asked for the final answer")
        return final_answer(messages, usage, model, **extra)


def tool_request(message):
    calls = [{"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
             for c in message.tool_calls]
    return {"role": "assistant", "content": message.content or "", "tool_calls": calls}


async def run_tool(mcp, call):
    try:
        arguments = json.loads(call.function.arguments or "{}")
        result = await mcp.call_tool(call.function.name, arguments)
        return "".join(getattr(part, "text", "") for part in result.content)
    except Exception as error:
        return f"Tool error: {error}"


def final_answer(messages, usage, model, **extra):
    notes = []
    for m in messages[1:]:
        if m["role"] == "tool":
            notes.append("Tool result:\n" + m["content"][:3000])
        elif m["role"] == "assistant" and m.get("tool_calls"):
            called = [f'{c["function"]["name"]}({c["function"]["arguments"]})' for c in m["tool_calls"]]
            notes.append("You called: " + ", ".join(called))
        elif m.get("content"):
            notes.append(m["content"])
    text = (messages[0]["content"] + "\n\nWhat you found with the tools:\n" + "\n\n".join(notes)
            + "\n\nDo not call any tools. Give only the final JSON answer now.")
    return ask([{"role": "user", "content": text}], usage, model=model, **extra).content
