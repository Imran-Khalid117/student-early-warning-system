"""Synchronous ASGI test client that avoids Starlette TestClient's AnyIO portal."""
import anyio
import httpx
from functools import partial


async def _run_inline(func, *args, **kwargs):
    """Test-only substitute for AnyIO's worker-thread bridge.

    The execution sandbox cannot start AnyIO worker threads, while the
    application endpoints are synchronous. Keeping this override in tests
    avoids changing production concurrency or password hashing behavior.
    """
    kwargs.pop('limiter', None)
    return func(*args, **kwargs)


import fastapi.concurrency
import fastapi.routing
import anyio.to_thread
import starlette.concurrency
import starlette.routing

fastapi.concurrency.run_in_threadpool = _run_inline
fastapi.routing.run_in_threadpool = _run_inline
starlette.concurrency.run_in_threadpool = _run_inline
starlette.routing.run_in_threadpool = _run_inline
anyio.to_thread.run_sync = _run_inline


class TestClient:
    __test__ = False
    def __init__(self, app):
        self.app = app
        self.headers = httpx.Headers()
        self.cookies = httpx.Cookies()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    async def _send(self, method, url, **kwargs):
        kwargs.setdefault('headers', self.headers)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='http://testserver') as client:
            client.cookies.update(self.cookies)
            response = await client.request(method, url, **kwargs)
        self.cookies.update(response.cookies)
        return response

    def request(self, method, url, **kwargs):
        return anyio.run(partial(self._send, method, url, **kwargs))

    def get(self, url, **kwargs): return self.request('GET', url, **kwargs)
    def post(self, url, **kwargs): return self.request('POST', url, **kwargs)
    def put(self, url, **kwargs): return self.request('PUT', url, **kwargs)
    def patch(self, url, **kwargs): return self.request('PATCH', url, **kwargs)
    def delete(self, url, **kwargs): return self.request('DELETE', url, **kwargs)
