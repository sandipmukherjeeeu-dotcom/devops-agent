"""Optional bounded, read-only polling on the native single-worker service."""
import asyncio
from contextlib import asynccontextmanager, suppress
import logging
import os
from .github_ci import configuration, applicable, refresh
from .store import TeamStore

def install_ci_scheduler(app):
    previous=app.router.lifespan_context
    @asynccontextmanager
    async def lifespan(app):
        async with previous(app):
            interval=int(os.environ.get("DEVOPS_GITHUB_POLL_INTERVAL","0"))
            if interval and interval<60:
                raise RuntimeError("GitHub poll interval must be zero or >=60 seconds")
            cfg=configuration()
            if interval and cfg is None:
                raise RuntimeError("GitHub repository must be configured when polling is enabled")
            cursor=0
            def cycle():
                nonlocal cursor
                store=TeamStore(app.state.store.path)
                active=[t for t in store.list() if applicable(t) and t["state"] in
                        ("developed","qa_passed","qa_failed","release_ready")]
                # Bounded budget; no automated actions against provider.
                if not active: return
                start=cursor%len(active)
                batch=(active[start:]+active[:start])[:2]
                cursor=(start+len(batch))%len(active)
                for ticket in batch:
                    try:
                        refresh(store,ticket,cfg)
                    except (ValueError,OSError):
                        logging.getLogger(__name__).warning("CI observation skipped; refresh manually")
            async def loop():
                while True:
                    try:
                        await asyncio.to_thread(cycle)
                    except Exception:
                        logging.getLogger(__name__).warning("CI observation cycle unavailable")
                    await asyncio.sleep(interval)
            task=asyncio.create_task(loop()) if interval else None
            try:
                yield
            finally:
                if task:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
    app.router.lifespan_context=lifespan
    return app
