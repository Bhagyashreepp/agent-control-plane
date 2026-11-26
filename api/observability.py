import os

from fastapi import Depends, FastAPI, Response
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from api.permissions import public_route

TOOL_CALLS = Counter(
    "control_plane_tool_calls_total", "Gateway tool calls", ("agent_id", "decision")
)
TOOL_COST = Counter("control_plane_tool_cost_total", "Declared tool cost", ("agent_id",))
APPROVAL_LATENCY = Histogram(
    "control_plane_approval_latency_seconds", "Time from approval request to decision"
)


def configure_observability(app: FastAPI, service_name: str) -> None:
    if trace.get_tracer_provider().__class__.__name__ == "ProxyTracerProvider":
        provider = TracerProvider(resource=Resource.create({SERVICE_NAME: service_name}))
        if os.getenv("OTEL_CONSOLE_EXPORTER") == "1":
            provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)

    @app.get("/metrics", include_in_schema=False, dependencies=[Depends(public_route)])
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
