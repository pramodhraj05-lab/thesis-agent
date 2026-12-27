import time

from agents import prompts
from agents.ai import MODEL, Usage, ask, read_json
from agents.mcp_agent import ask_with_tools
from agents.rag import search_laws

CONFIGS = [(rag, mcp, multi) for rag in (0, 1) for mcp in (0, 1) for multi in (0, 1)]


def config_name(rag, mcp, multi):
    return f"rag{int(rag)}_mcp{int(mcp)}_multi{int(multi)}"


def run(scenario, rag=False, mcp=False, multi=False, model=MODEL, **extra):
    usage = Usage()
    start = time.time()
    if multi:
        answer = two_agents(scenario, rag, mcp, usage, model, **extra)
    else:
        answer = one_agent(scenario, rag, mcp, usage, model, **extra)
    return answer, usage, time.time() - start


def one_agent(scenario, rag, mcp, usage, model, **extra):
    prompt = prompts.ONE_AGENT.format(scenario=scenario)
    if rag:
        prompt += add_law_text(scenario, usage)
    prompt += prompts.ONE_AGENT_JSON
    return ask_agent(prompt, ["requirements", "articles"], mcp, usage, model, **extra)


def two_agents(scenario, rag, mcp, usage, model, **extra):
    prompt_1 = prompts.AGENT_1.format(scenario=scenario)
    answer_1 = ask_agent(prompt_1, ["requirements"], False, usage, model, **extra)
    requirements = answer_1["requirements"]
    usage.trace.append(f"Agent 1 (requirements): {len(requirements)} requirements")

    requirement_lines = "\n".join(f"- {r}" for r in requirements)
    prompt_2 = prompts.AGENT_2.format(scenario=scenario, requirements=requirement_lines)
    if rag:
        prompt_2 += add_law_text(scenario, usage)
    prompt_2 += prompts.AGENT_2_JSON
    answer_2 = ask_agent(prompt_2, ["articles"], mcp, usage, model, **extra)
    usage.trace.append(f"Agent 2 (compliance): {len(answer_2['articles'])} articles")

    return {"requirements": requirements, "articles": answer_2["articles"]}


def add_law_text(scenario, usage):
    law_text, found = search_laws(scenario)
    usage.trace.append(f"RAG: retrieved {found}")
    return prompts.LAW_TEXT + law_text


def ask_agent(prompt, keys, use_mcp, usage, model, **extra):
    if use_mcp:
        return ask_with_tools(prompt + prompts.TOOLS_HINT, keys, usage, model, **extra)
    message = ask([{"role": "user", "content": prompt}], usage, model=model, **extra)
    return read_json(message.content, *keys)
