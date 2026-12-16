"""Allowlist numeric telemetry; no text, provider bodies, SQL or account identifiers."""
import math
import time
from contextlib import asynccontextmanager
from uuid import UUID

TIMING_KEYS = frozenset({
    'capabilities_seconds','context_preparation_seconds','provider_first_token_seconds',
    'provider_final_content_seconds','provider_seconds','provider_admission_seconds',
    'provider_headers_seconds','safety_validation_seconds','private_pipeline_seconds',
    'database_persistence_seconds','database_commit_seconds','tokens_per_second','prompt_tokens',
    'provider_input_tokens','provider_output_tokens',
})
DIAGNOSTICS = frozenset({
    'stream_format','json_or_schema','refusal_channel','reasoning_or_tool_channel',
    'delta_format','finish_reason','usage_schema','incomplete_sse','missing_terminal',
    'empty_final_text','control_marker','connect_timeout','inactivity_timeout',
    'total_timeout','first_content_timeout','transport_timeout','connect_error',
    'read_error','transport_error',
})


@asynccontextmanager
async def measured_transaction(db, timings):
    """Existing transaction owner; time successful ORM commit separately from body.

    Commit timing is emitted after commit, never persisted by an extra transaction.
    Failed/ambiguous commits propagate unchanged and have no success timing.
    """
    async with db.begin():
        yield
        began = time.monotonic()
    timings['database_commit_seconds'] = time.monotonic() - began


def sanitized_generation_fields(record):
    result={}
    try:
        result['generation_id']=str(UUID(getattr(record,'generation_id','')))
    except (ValueError, TypeError, AttributeError):
        pass
    code=getattr(record,'code',None)
    if isinstance(code,str) and code in {'provider_unavailable','provider_timeout','invalid_provider_response',
                'context_limit','unsupported_capability','inference_disabled'}:
        result['code']=code
    category=getattr(record,'diagnostic_category',None)
    if isinstance(category,str) and (category in DIAGNOSTICS or (category.startswith('http_')
                                  and len(category)==8 and category[5:].isdigit())):
        result['diagnostic_category']=category
    values=getattr(record,'timings',{})
    if isinstance(values,dict):
        result['timings']={k:v for k,v in values.items() if k in TIMING_KEYS and
            type(v) in (float,int) and math.isfinite(v) and 0<=v<=1e9}
    return result
