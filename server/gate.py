"""The one way out.

Every tool is registered through `add_tool`. A tool hands back Records, each with a tier, and the gate passes on only
the ones this server may show. A tool can't skip the check, because anything that isn't a Record is refused.
"""
import inspect
import logging

from tiers import Record

log = logging.getLogger("helios.gate")
MAX_RESULTS = 20
FAILED = "that didn't work; the reason is in the server's log"


def guard(policy, tool):
    """`tool`, wrapped so that only what `policy` allows gets out."""
    def run(*args, **kwargs):
        shown = []
        try:
            for record in tool(*args, **kwargs):
                if not isinstance(record, Record):
                    raise TypeError(f"{tool.__name__} returned something with no tier")
                if policy.allows(record.tier):
                    shown.append(record.data)
                if len(shown) >= MAX_RESULTS:
                    break
        except Exception:
            # The message could quote a private record, so it stays here.
            log.exception("%s failed", tool.__name__)
            return {"error": FAILED}
        return {"count": len(shown), "results": shown}

    run.__name__ = tool.__name__
    run.__doc__ = tool.__doc__
    run.__signature__ = inspect.signature(tool).replace(return_annotation=dict)
    return run


def add_tool(server, policy, tool):
    server.tool(structured_output=False)(guard(policy, tool))
