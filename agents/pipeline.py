"""The agent, with 3 on/off switches. This is the thesis experiment: 2 x 2 x 2 = 8 configurations.

  RAG   on  -> the 5 closest law articles are found and added to the prompt
  MCP   on  -> the agent finds tools on the MCP server and decides itself which articles to read
  MULTI on  -> two agents work in a chain:
                 Agent 1 (requirements): scenario -> security requirements
                 Agent 2 (compliance):   requirements -> law articles
               off -> one agent does both jobs (the baseline)

With every switch off this is the baseline (Model 1). With every switch on it is the full system (Model 2).
"""
import time

from agents import prompts
from agents.ai import MODEL, Usage, ask, read_json
from agents.mcp_agent import ask_with_tools
from agents.rag import search_laws

# The 8 configurations: (rag, mcp, multi), each 0 (off) or 1 (on)
CONFIGS = [(rag, mcp, multi) for rag in (0, 1) for mcp in (0, 1) for multi in (0, 1)]


def config_name(rag, mcp, multi):
    """(1, 0, 1) -> 'rag1_mcp0_multi1'"""
    return f"rag{int(rag)}_mcp{int(mcp)}_multi{int(multi)}"


def run(scenario, rag=False, mcp=False, multi=False, model=MODEL, **extra):
    """Run one scenario through one configuration. Returns (answer, usage, seconds).
    answer is a dict: {"requirements": [...], "articles": [...]}"""
    usage = Usage()
    start = time.time()
    if multi:
        answer = two_agents(scenario, rag, mcp, usage, model, **extra)
    else:
        answer = one_agent(scenario, rag, mcp, usage, model, **extra)
    return answer, usage, time.time() - start


def one_agent(scenario, rag, mcp, usage, model, **extra):
    """One agent finds the requirements AND the articles in one go."""
    prompt = prompts.ONE_AGENT.format(scenario=scenario)
    if rag:
        prompt += add_law_text(scenario, usage)
    prompt += prompts.ONE_AGENT_JSON
    return ask_agent(prompt, ["requirements", "articles"], mcp, usage, model, **extra)


def two_agents(scenario, rag, mcp, usage, model, **extra):
    """Agent 1 lists the requirements. Agent 2 maps them to articles.
    Only Agent 2 gets the RAG law text and the MCP tools."""
    # Agent 1: requirements only (no laws, no tools)
    prompt_1 = prompts.AGENT_1.format(scenario=scenario)
    answer_1 = ask_agent(prompt_1, ["requirements"], False, usage, model, **extra)
    requirements = answer_1["requirements"]
    usage.trace.append(f"Agent 1 (requirements): {len(requirements)} requirements")

    # Agent 2: requirements -> articles
    requirement_lines = "\n".join(f"- {r}" for r in requirements)
    prompt_2 = prompts.AGENT_2.format(scenario=scenario, requirements=requirement_lines)
    if rag:
        prompt_2 += add_law_text(scenario, usage)
    prompt_2 += prompts.AGENT_2_JSON
    answer_2 = ask_agent(prompt_2, ["articles"], mcp, usage, model, **extra)
    usage.trace.append(f"Agent 2 (compliance): {len(answer_2['articles'])} articles")

    return {"requirements": requirements, "articles": answer_2["articles"]}


def add_law_text(scenario, usage):
    """RAG step: find the 5 closest articles and return the text to add to the prompt."""
    law_text, found = search_laws(scenario)
    usage.trace.append(f"RAG: retrieved {found}")
    return prompts.LAW_TEXT + law_text


def ask_agent(prompt, keys, use_mcp, usage, model, **extra):
    """Ask one agent and return its JSON answer as a dict.
    With MCP on, the agent may use the tools first (see mcp_agent.py)."""
    if use_mcp:
        return ask_with_tools(prompt + prompts.TOOLS_HINT, keys, usage, model, **extra)
    message = ask([{"role": "user", "content": prompt}], usage, model=model, **extra)
    return read_json(message.content, *keys)
