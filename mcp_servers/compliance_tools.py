"""MCP server: two tools that let the AI agent read the official GDPR, NIS2 and AI Act text.

The agent does NOT know these tools in advance. When the MCP switch is on, the agent connects
here, asks "what tools do you have?" and then decides by itself which ones to call.
Both tools only READ. They cannot change anything.

Test it on its own:  python -m mcp_servers.compliance_tools
"""
from mcp.server.mcpserver import MCPServer

from agents.laws import find_law, lookup, parse, titles

server = MCPServer("compliance-tools", instructions="Read the official text of GDPR, NIS2 and the EU AI Act (from EUR-Lex).")

MAX_TEXT = 3000  # how many characters of an article we send back (keeps the AI's input small)


@server.tool()
def list_articles(law: str) -> str:
    """List every article of one EU law with its title. Use it to find which article numbers
    cover a topic. law must be one of: "GDPR", "NIS2", "AI Act"."""
    name = find_law(law)
    if not name:
        return f"Unknown law '{law}'. Use one of: GDPR, NIS2, AI Act."
    lines = [f"{name} Art. {number}: {title}" for number, title in sorted(titles(name).items())]
    return "\n".join(lines)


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
    shortened = " [...text shortened]" if len(text) > MAX_TEXT else ""
    return f"{found['id']} ({found['title']}, official PDF page {found['page']})\n{text[:MAX_TEXT]}{shortened}"


if __name__ == "__main__":
    server.run()  # talks to the agent through stdin and stdout
