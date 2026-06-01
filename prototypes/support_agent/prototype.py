from __future__ import annotations

from pydantic_ai import Agent, RunContext

from platform_sdk import PlatformDeps, get_database, get_service, platform_model, requires_auth


@requires_auth
async def run_chat(message: str, deps: PlatformDeps) -> str:
    agent = Agent(
        platform_model("support.fast"),
        deps_type=PlatformDeps,
        instructions=(
            "You are a concise support agent. Use the knowledge base for policy questions. "
            "When the user asks to open or track a support issue, propose a Jira ticket instead "
            "of claiming an external ticket was created. Keep the final answer action oriented."
        ),
    )

    @agent.tool
    async def search_knowledge_base(ctx: RunContext[PlatformDeps], query: str) -> list[dict[str, object]]:
        async with get_database("support-kb", ctx=ctx) as db:
            return await db.vector_search(query, limit=5)

    @agent.tool
    @requires_auth
    async def create_ticket(ctx: RunContext[PlatformDeps], issue: str, priority: str) -> dict[str, object]:
        async with get_service("jira", ctx=ctx) as jira:
            return await jira.create_issue(issue=issue, priority=priority)

    @agent.tool
    async def notify_support_channel(ctx: RunContext[PlatformDeps], message: str) -> dict[str, object]:
        async with get_service("slack", ctx=ctx) as slack:
            return await slack.notify(channel="#local-support", message=message)

    result = await agent.run(message, deps=deps)
    return str(result.output)
