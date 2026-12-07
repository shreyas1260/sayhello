"""MCP server exposing Say Hello's controlled maintenance tools over stdio."""

from mcp.server.fastmcp import FastMCP
from maintenance import tools

mcp = FastMCP("say-hello-maintenance")


@mcp.tool()
async def get_production_status() -> dict:
    """Inspect live /health endpoint, metrics, and current production deployment."""
    return await tools.get_production_status()


@mcp.tool()
def get_recent_errors(limit: int = 50) -> list[str]:
    """Read the last `limit` redacted warning/error lines from the error log."""
    return tools.get_recent_errors(limit=limit)


@mcp.tool()
async def inspect_failed_sessions(limit: int = 20) -> list[dict]:
    """Read-only inspection of sessions that ended unexpectedly (no message content)."""
    return await tools.inspect_failed_sessions(limit=limit)


@mcp.tool()
async def inspect_matching_metrics() -> dict:
    """Return queue, active session, report, and access/maintenance mode metrics."""
    return await tools.inspect_matching_metrics()


@mcp.tool()
def run_test_suite() -> dict:
    """Run the automated pytest suite and return pass/fail status."""
    return tools.run_test_suite()


@mcp.tool()
def create_fix(branch_name: str, description: str) -> dict:
    """Create an isolated git fix branch without touching the running bot."""
    return tools.create_fix(branch_name=branch_name, description=description)


@mcp.tool()
def deploy_staging() -> dict:
    """Run tests and record a verified staging deployment candidate."""
    return tools.deploy_staging()


@mcp.tool()
def deploy_production(approved: bool = False) -> dict:
    """Promote to production ONLY when approved=True and tests pass."""
    return tools.deploy_production(approved=approved)


@mcp.tool()
def rollback_deployment(approved: bool = False) -> dict:
    """Roll back to the previous production deployment ONLY when approved=True."""
    return tools.rollback_deployment(approved=approved)


if __name__ == "__main__":
    mcp.run()
