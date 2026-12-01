"""MCP server: tools that let an AI agent read the official GDPR, NIS2 and EU AI Act text itself.

The agent does NOT know these tools in advance. When the MCP switch is on, the agent
connects to this server, asks "what tools do you have?" (tool discovery), and then decides
by itself which tools to call. This is the "MCP" part of the thesis architecture.

Run on its own (for testing):  python -m mcp_servers.compliance_tools
"""
from mcp.server.mcpserver import MCPServer
from agents.law_lookup import LAWS, lookup, parse, titles

server = MCPServer(
    "compliance-tools",
    instructions="Read the official text of GDPR, NIS2 and the EU AI Act (from EUR-Lex).",
)

MAX_TEXT = 3000   # characters of article text returned, to keep the model's input small

@server.tool()
def list_articles(law: str) -> str:
    """List every article of one EU law with its title. Use it to find which article numbers
    cover a topic. law must be one of: "GDPR", "NIS2", "AI Act"."""
    name = next((k for k in LAWS if k.lower() == law.strip().lower()), None)
    if not name:
        return f"Unknown law '{law}'. Use one of: GDPR, NIS2, AI Act."
    return "\n".join(f"{name} Art. {n}: {t}" for n, t in sorted(titles(name).items()))

@server.tool()
def get_article(ref: str) -> str:
    """Read the official text of one article, to check whether it really requires a measure.
    ref example: "GDPR Art. 32", "NIS2 Art. 21", "AI Act Art. 14"."""
    if not parse(ref):
        return f"Could not read '{ref}'. Use the format 'GDPR Art. 32'."
    found = lookup(ref)
    if not found:
        return f"{ref} does not exist in the official text."
    text = found["text"]
    cut = " [...text shortened]" if len(text) > MAX_TEXT else ""
    return f"{found['id']} ({found['title']}, official PDF page {found['page']})\n{text[:MAX_TEXT]}{cut}"

if __name__ == "__main__":
    server.run()   # talks to the agent over stdin/stdout
