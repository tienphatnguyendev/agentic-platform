from __future__ import annotations

from pydantic_ai import Agent

from platform_sdk import PlatformDeps, platform_model


async def run_chat(message: str, deps: PlatformDeps) -> str:
    agent = Agent(
        platform_model("support.fast"),
        deps_type=PlatformDeps,
        instructions=(
            "You are a concise support agent. Answer the user's support question clearly, "
            "avoid unsupported promises, and keep the response action oriented."
        ),
    )
    result = await agent.run(message, deps=deps)
    return str(result.output)
