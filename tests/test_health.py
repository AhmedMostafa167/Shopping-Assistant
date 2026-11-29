import asyncio
from types import SimpleNamespace

from starlette.responses import Response

from routes import health
from routes.health import liveness, readiness
from utils.metrics import REQUEST_COUNT, PrometheusMiddleware


class FakeSession:
    def __init__(self, error=None, delay=0.0):
        self.error = error
        self.delay = delay

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def execute(self, statement):
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error


def request_with_database(session: FakeSession):
    return SimpleNamespace(app=SimpleNamespace(db_client=lambda: session))


def test_liveness_answers_without_touching_any_dependency():
    result = asyncio.run(liveness(app_settings=SimpleNamespace(APP_VERSION="1.2.3")))

    assert result == {"status": "ok", "app_version": "1.2.3"}


def test_readiness_is_ok_when_the_database_answers():
    result = asyncio.run(readiness(request_with_database(FakeSession())))

    assert result == {"status": "ready", "database": "ok"}


def test_readiness_is_503_when_the_database_fails():
    response = asyncio.run(readiness(request_with_database(FakeSession(error=ConnectionError("refused")))))

    assert response.status_code == 503


def test_readiness_is_503_when_the_database_hangs(monkeypatch):
    monkeypatch.setattr(health, "DATABASE_CHECK_TIMEOUT_SECONDS", 0.05)

    response = asyncio.run(readiness(request_with_database(FakeSession(delay=1.0))))

    assert response.status_code == 503


def _requests_counted(path: str) -> float:
    return sum(
        sample.value
        for metric in REQUEST_COUNT.collect()
        for sample in metric.samples
        if sample.name == "total_requests_total" and sample.labels.get("path") == path
    )


def _dispatch(path: str) -> None:
    request = SimpleNamespace(method="GET", scope={"route": SimpleNamespace(path=path)}, url=SimpleNamespace(path=path))

    async def call_next(_request):
        return Response(status_code=200)

    middleware = PrometheusMiddleware.__new__(PrometheusMiddleware)
    asyncio.run(middleware.dispatch(request, call_next))


def test_health_probes_are_not_counted_as_traffic_but_other_requests_are():
    before_health = _requests_counted("/health/ready")
    before_chat = _requests_counted("/api/v1/chat")

    _dispatch("/health/ready")
    _dispatch("/api/v1/chat")

    assert _requests_counted("/health/ready") == before_health
    assert _requests_counted("/api/v1/chat") == before_chat + 1
