---
name: mcp-builder
description: Build MCP (Model Context Protocol) servers that give Claude new tools. Use it when the user wants to make an MCP server, add tools to Claude, or connect an outside service.
---

# Build an MCP server

MCP is the Model Context Protocol. It is a shared way for an AI app to talk to an outside program. That program is called an MCP server.

## What a server offers

An MCP server can offer three kinds of things:
- **Tools**: functions Claude can call, like API endpoints.
- **Resources**: data Claude can read, like files or rows in a table.
- **Prompts**: ready-made prompt templates.

## A Python server

### 1. Set up

```bash
mkdir my-mcp-server && cd my-mcp-server
python3 -m venv .venv && source .venv/bin/activate
pip install "mcp[cli]>=1.2,<2"
```

### 2. Write the server

`FastMCP` turns a typed Python function into a tool. The docstring becomes the tool's description.

```python
"""my_server.py: a small MCP server."""

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("my-server")


@mcp.tool()
def hello(name: str) -> str:
    """Say hello to someone."""
    return f"Hello, {name}!"


@mcp.tool()
def add_numbers(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


if __name__ == "__main__":
    mcp.run()
```

`mcp.run()` talks over stdin and stdout. That is how Claude Code starts a local server.

### 3. Add it to Claude Code

```bash
claude mcp add my-server -- python3 /full/path/to/my_server.py
claude mcp list
```

## A TypeScript server

### 1. Set up

```bash
mkdir my-mcp-server && cd my-mcp-server
npm init -y
npm pkg set type=module
npm install @modelcontextprotocol/sdk@1 zod@3
npm install -D tsx typescript
```

### 2. Write the server

```typescript
// src/index.ts
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";

const server = new McpServer({ name: "my-server", version: "1.0.0" });

server.registerTool(
  "hello",
  {
    description: "Say hello to someone",
    inputSchema: { name: z.string().describe("Name to greet") },
  },
  async ({ name }) => ({ content: [{ type: "text", text: `Hello, ${name}!` }] }),
);

await server.connect(new StdioServerTransport());
```

Add it with `claude mcp add my-server -- npx tsx /full/path/to/src/index.ts`.

## More patterns

### Call an outside API

```python
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("weather-server")


@mcp.tool()
async def get_weather(city: str) -> str:
    """Get the weather now for a city."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://api.weatherapi.com/v1/current.json",
            params={"key": "YOUR_API_KEY", "q": city},
        )
    data = resp.json()["current"]
    return f"{city}: {data['temp_c']}C, {data['condition']['text']}"
```

Read the key from the server's settings. Do not write it in the code.

### Read a database

Open the file read-only. Then a bad query cannot change the data.

```python
import sqlite3
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("db-server")


@mcp.tool()
def query_db(sql: str) -> str:
    """Run a read-only SQL query."""
    with sqlite3.connect("file:data.db?mode=ro", uri=True) as conn:
        return str(conn.execute(sql).fetchall())
```

### Resources

A resource is data Claude can read. It has a URI. A URI with `{path}` in it is a template.

```python
@mcp.resource("config://settings")
def get_settings() -> str:
    """The app settings."""
    with open("settings.json") as f:
        return f.read()


@mcp.resource("file://{path}")
def read_file(path: str) -> str:
    """Read a file from the work folder."""
    with open(path) as f:
        return f.read()
```

## Test it

The MCP Inspector is a web page for trying a server by hand. You can list its tools and call them.

```bash
npx @modelcontextprotocol/inspector python3 my_server.py
npx @modelcontextprotocol/inspector npx tsx src/index.ts
```

## Good habits

1. **Clear descriptions**: Claude reads them to choose a tool.
2. **Check input**: never trust the values a tool gets.
3. **Clear errors**: say what went wrong and how to fix it.
4. **Async for slow work**: use `async` for network and file calls.
5. **Keep it safe**: guard any tool that can change or delete things.
6. **Safe to retry**: a tool that runs twice should do no harm.
