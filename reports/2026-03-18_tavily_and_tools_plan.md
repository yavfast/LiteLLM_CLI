# Tavily and Built-in Tools Extension Plan

- Add built-in Tavily web search tool with OpenAI-compatible function schema.
- Add local system status built-in tool for CPU, RAM, storage checks.
- Extend LiteLLM provider with a tool-calling loop and execution traces.
- Extend CLI with model override and direct `/web` and `/status` commands.
- Add unit tests for Tavily parsing, system status, registry wiring, and mock tool usage.
- Add optional live integration tests for Ollama and GitHub Copilot models.