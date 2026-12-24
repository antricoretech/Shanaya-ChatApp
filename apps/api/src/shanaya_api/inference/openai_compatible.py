"""Local-only Chat Completions adapter. Provider events stay private until gated."""

import asyncio
import json
import time
from urllib.parse import urlsplit
from types import SimpleNamespace
import httpx

from shanaya_api.inference.contracts import (
    Cancellation,
    Completed,
    FinishReason,
    GenerationResult,
    GenerationSettings,
    ModelCapabilities,
    ProviderError,
    ProviderErrorCode,
    TextDelta,
    Usage,
    UsageEvent,
)
from shanaya_api.inference.sse import SSEDecoder

CONTROL_MARKERS = (
    "<think",
    "</think",
    "<|im_start|>",
    "<|im_end|>",
    "[system_prompt]",
    "[/system_prompt]",
    "[inst]",
    "[/inst]",
    "[analysis]",
    "<|analysis|>",
    "<|final|>",
)


class OpenAICompatibleAdapter:
    def __init__(self, settings, *, profile=None, client=None, resources=None):
        self.settings = settings
        self.resources = resources
        self.is_cloud = getattr(settings, "llm_provider", "cloud_api") == "cloud_api"
        self.is_groq_cloud = self.is_cloud and "groq.com" in getattr(settings, "llm_base_url", "").lower()
        if profile is not None:
            self.profile = profile
        elif settings.llm_model:
            self.profile = SimpleNamespace(
                model_key=settings.llm_model,
                repository="cloud-openai-compatible",
                revision="cloud-api",
                artifact=settings.llm_model,
                sha256="cloud-api",
                quantization="cloud",
                runtime_version="cloud-openai-v1",
                context_tokens=getattr(settings, "persona_context_tokens", 8192),
                output_tokens=getattr(settings, "persona_output_tokens", 512),
                trained_context_tokens=max(32768, getattr(settings, "persona_context_tokens", 8192)),
                native_metadata=False,
                parameters=GenerationSettings(),
                options=SimpleNamespace(reasoning_effort=None, enable_thinking=None),
            )
        else:
            self.profile = None
        self.client = client
        self.owns_client = client is None
        self._status = None
        self._checked = 0.0

    def http(self):
        if self.client is None:
            headers = {"Accept-Encoding": "identity"}
            if self.settings.llm_api_key:
                headers["Authorization"] = (
                    "Bearer " + self.settings.llm_api_key.get_secret_value()
                )
            self.client = httpx.AsyncClient(
                base_url=self.settings.llm_base_url + "/",
                headers=headers,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(
                    self.settings.llm_read_seconds,
                    connect=self.settings.llm_connect_seconds,
                ),
            )
        return self.client

    async def close(self):
        if self.client is not None and self.owns_client:
            await self.client.aclose()

    async def probe(self, *, force=False):
        cache_ttl = 300 if (self.is_cloud and self._status and self._status.get("status") == "ready") else 3
        if self._status and not force and time.monotonic() - self._checked < cache_ttl:
            return self._status
        self._checked = time.monotonic()
        if not self.profile:
            self._status = {
                "status": "unavailable",
                "reason": "unverified_profile",
                "model_label": None,
            }
            return self._status
        try:
            probe_headers = None
            probe_url = "models"
            if self.owns_client:
                from shanaya_api.inference.key_pool import get_ordered_llm_candidates
                from shanaya_api.inference.provider_presets import get_provider_preset

                cands = get_ordered_llm_candidates(self.settings)
                if cands:
                    preset = get_provider_preset(cands[0].provider)
                    probe_headers = {
                        "Authorization": f"Bearer {cands[0].api_key}",
                        **(preset.get("extra_headers") or {}),
                    }
                    probe_url = f"{cands[0].base_url.rstrip('/')}/models"
                    probe_model = cands[0].model
                else:
                    probe_model = self.profile.model_key
            else:
                probe_model = self.profile.model_key
            async with asyncio.timeout(self.settings.llm_connect_seconds + 2):
                response = await self.http().get(probe_url, headers=probe_headers)
                response.raise_for_status()
                found = self.is_cloud or any(
                    row.get("id") == probe_model
                    for row in response.json().get("data", [])
                )
                if not found:
                    raise ValueError()
            self._status = {
                "status": "ready",
                "reason": None,
                "model_label": f"Cloud API · {self.profile.model_key}",
            }
        except (
            httpx.HTTPError,
            OSError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
            StopIteration,
        ):
            self._status = {
                "status": "unavailable",
                "reason": "model_not_ready",
                "model_label": None,
            }
        return self._status

    async def capabilities(self):
        if (await self.probe())["status"] != "ready":
            return ()
        return (
            ModelCapabilities(
                model_key=self.profile.model_key,
                trained_context_tokens=self.profile.trained_context_tokens,
                loaded_context_tokens=self.profile.context_tokens,
                streaming=True,
                exact_token_count=False,
                supported_parameters=(
                    "temperature",
                    "top_p",
                    "max_output_tokens",
                    "seed",
                ),
            ),
        )

    def payload(self, request, *, model_override: str | None = None, provider_override: str | None = None):
        allow_cloud_override = self.is_cloud and "groq.com" in getattr(self.settings, "llm_base_url", "").lower()
        if self.profile is None or (
            not model_override and request.model.model_key != self.profile.model_key and not allow_cloud_override
        ):
            raise ProviderError(ProviderErrorCode.UNAVAILABLE)
        request.model.validate_settings(request.settings)
        if request.settings.max_output_tokens > self.profile.output_tokens:
            raise ProviderError(ProviderErrorCode.CONTEXT_LIMIT)

        from shanaya_api.inference.provider_presets import get_provider_preset

        preset = get_provider_preset(provider_override or "Groq")
        target_model = model_override or (request.model.model_key if allow_cloud_override else self.profile.model_key)
        result = {
            "model": target_model,
            "messages": [m.model_dump() for m in request.messages],
            "temperature": request.settings.temperature,
            "top_p": request.settings.top_p,
            "max_tokens": request.settings.max_output_tokens,
            "stream": True,
        }
        if preset.get("supports_stream_options", True):
            result["stream_options"] = {"include_usage": True}
        if self.is_cloud:
            result["frequency_penalty"] = 0.55
            result["presence_penalty"] = 0.50
        if request.settings.seed is not None and preset.get("supports_seed", True):
            result["seed"] = request.settings.seed
        options = self.profile.options
        if options.reasoning_effort is not None and (not provider_override or provider_override == "Groq"):
            result["reasoning_effort"] = options.reasoning_effort
        elif self.is_cloud and "gpt-oss" in str(result["model"]).lower():
            result["reasoning_effort"] = "low"
        if options.enable_thinking is not None and (not provider_override or provider_override == "Groq"):
            result["chat_template_kwargs"] = {"enable_thinking": False}
        return result

    async def count_tokens(self, messages):
        # SDK 1.5 cannot apply the verified per-request non-thinking override.
        # Its template count differs; never misrepresent it as exact.
        return None

    def stream(self, request, cancellation: Cancellation):
        return self.timed_stream(request, cancellation, {})

    async def timed_stream(self, request, cancellation: Cancellation, timings):
        owner = asyncio.current_task()

        async def interrupt():
            await cancellation.wait()
            if not owner.cancelling():
                owner.cancel()

        watcher = asyncio.create_task(interrupt())
        try:
            if not self.owns_client:
                async for event in self._stream(request, cancellation, timings):
                    yield event
                return

            from shanaya_api.inference.key_pool import (
                clear_account_cooldown,
                get_ordered_llm_candidates,
                mark_account_cooldown,
                record_llm_event,
                smart_cooldown_seconds,
                update_account_telemetry,
            )

            candidates = get_ordered_llm_candidates(self.settings)
            if not candidates:
                async for event in self._stream(request, cancellation, timings):
                    yield event
                return

            last_err: Exception | None = None
            first_failed_id: str | None = None
            for idx, cand in enumerate(candidates):
                emitted = False
                tel_out: dict = {"prompt_tokens": 0, "completion_tokens": 0, "status_code": None, "headers_info": {}}
                attempt_t0 = time.monotonic()
                try:
                    async for event in self._stream(
                        request,
                        cancellation,
                        timings,
                        api_key_override=cand.api_key,
                        base_url_override=cand.base_url,
                        model_override=cand.model,
                        provider_override=cand.provider,
                        telemetry_out=tel_out,
                    ):
                        if isinstance(event, TextDelta):
                            emitted = True
                        elif isinstance(event, UsageEvent):
                            tel_out["prompt_tokens"] = event.usage.input_tokens or 0
                            tel_out["completion_tokens"] = event.usage.output_tokens or 0
                        yield event
                    latency_ms = int((time.monotonic() - attempt_t0) * 1000)
                    hdr_info = tel_out.get("headers_info") or {}
                    clear_account_cooldown(cand.id)
                    update_account_telemetry(
                        cand.id,
                        last_status_code=200,
                        last_latency_ms=latency_ms,
                        last_error="",
                        **hdr_info,
                    )
                    asyncio.create_task(
                        record_llm_event(
                            self.resources,
                            account_id=cand.id,
                            account_label=cand.label,
                            provider=cand.provider,
                            model=cand.model,
                            status_code=200,
                            outcome="success",
                            is_failover=(idx > 0),
                            failover_from_id=first_failed_id if idx > 0 else None,
                            latency_ms=latency_ms,
                            prompt_tokens=tel_out["prompt_tokens"],
                            completion_tokens=tel_out["completion_tokens"],
                            total_tokens=tel_out["prompt_tokens"] + tel_out["completion_tokens"],
                            headers_info=hdr_info,
                        )
                    )
                    return
                except ProviderError as err:
                    last_err = err
                    latency_ms = int((time.monotonic() - attempt_t0) * 1000)
                    status_code = tel_out.get("status_code")
                    hdr_info = tel_out.get("headers_info") or {}
                    diag = str(getattr(err, "diagnostic", "") or err.code.value)
                    err_body = str(getattr(err, "detail", "") or diag)
                    outcome = (
                        "rate_limited"
                        if status_code == 429
                        else "auth_error"
                        if status_code in (401, 402, 403)
                        else "timeout"
                        if err.code == ProviderErrorCode.TIMEOUT
                        else "server_error"
                    )
                    cooldown_s = smart_cooldown_seconds(status_code, hdr_info, err_body)
                    mark_account_cooldown(cand.id, f"{diag}: {err_body[:100]}", cooldown_s)
                    update_account_telemetry(
                        cand.id,
                        last_status_code=status_code,
                        last_latency_ms=latency_ms,
                        last_error=f"{diag}: {err_body[:120]}",
                        **hdr_info,
                    )
                    asyncio.create_task(
                        record_llm_event(
                            self.resources,
                            account_id=cand.id,
                            account_label=cand.label,
                            provider=cand.provider,
                            model=cand.model,
                            status_code=status_code,
                            outcome=outcome,
                            is_failover=(idx > 0),
                            failover_from_id=first_failed_id if idx > 0 else None,
                            latency_ms=latency_ms,
                            headers_info=hdr_info,
                            error_message=err_body[:350],
                        )
                    )
                    if first_failed_id is None:
                        first_failed_id = cand.id
                    if (
                        not emitted
                        and idx < len(candidates) - 1
                        and err.code in (ProviderErrorCode.UNAVAILABLE, ProviderErrorCode.TIMEOUT)
                    ):
                        continue
                    raise
            if last_err is not None:
                raise last_err
        finally:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)

    async def _stream(
        self,
        request,
        cancellation: Cancellation,
        timings=None,
        *,
        api_key_override: str | None = None,
        base_url_override: str | None = None,
        model_override: str | None = None,
        provider_override: str | None = None,
        telemetry_out: dict | None = None,
    ):
        timings = timings if timings is not None else {}
        admission_started = time.monotonic()
        cancellation.check()
        if not await self.capabilities():
            raise ProviderError(ProviderErrorCode.UNAVAILABLE)
        timings['provider_admission_seconds'] = time.monotonic() - admission_started
        parser = SSEDecoder()
        index = 0
        text = ""
        finished = None
        done = False
        first = False
        started = time.monotonic()
        failure_stage = "stream_format"
        try:
            async with (
                asyncio.timeout(request.timeouts.total_seconds) as total_deadline,
                asyncio.timeout(request.timeouts.first_token_seconds) as first_deadline,
            ):
                from shanaya_api.inference.provider_presets import extract_rate_limit_headers, get_provider_preset

                target_url = (
                    f"{base_url_override.rstrip('/')}/chat/completions"
                    if base_url_override
                    else "chat/completions"
                )
                preset = get_provider_preset(provider_override or "Groq")
                req_headers = (
                    {"Authorization": f"Bearer {api_key_override}", **(preset.get("extra_headers") or {})}
                    if api_key_override
                    else None
                )
                async with self.http().stream(
                    "POST",
                    target_url,
                    headers=req_headers,
                    json=self.payload(request, model_override=model_override, provider_override=provider_override),
                    timeout=httpx.Timeout(
                        request.timeouts.read_seconds,
                        connect=request.timeouts.connect_seconds,
                    ),
                ) as response:
                    timings['provider_headers_seconds'] = time.monotonic() - started
                    if telemetry_out is not None:
                        telemetry_out["status_code"] = response.status_code
                        telemetry_out["headers_info"] = extract_rate_limit_headers(response.headers)
                    if response.status_code != 200:
                        err_body = ""
                        try:
                            err_body = (await response.aread()).decode("utf-8", errors="ignore")[:300]
                        except Exception:
                            pass
                        error = ProviderError(
                            ProviderErrorCode.UNAVAILABLE
                            if response.status_code in {401, 402, 403, 404, 429, 500, 502, 503, 504}
                            else ProviderErrorCode.INVALID_RESPONSE
                        )
                        error.diagnostic = f"http_{response.status_code}"
                        error.detail = err_body
                        raise error
                    if not response.headers.get("content-type", "").startswith(
                        "text/event-stream"
                    ):
                        raise ValueError()
                    async for chunk in response.aiter_bytes():
                        cancellation.check()
                        if (
                            not first
                            and time.monotonic() - started
                            > request.timeouts.first_token_seconds
                        ):
                            raise ProviderError(ProviderErrorCode.TIMEOUT)
                        for _, data in parser.feed(chunk):
                            if done:
                                raise ValueError()
                            if data == "[DONE]":
                                done = True
                                continue
                            failure_stage = "json_or_schema"
                            packet = json.loads(data)
                            if not isinstance(packet, dict):
                                raise ValueError()
                            if packet.get("error"):
                                raise ValueError()
                            if (
                                packet.get("model")
                                and not provider_override
                                and packet["model"] != self.profile.model_key
                            ):
                                raise ValueError()
                            choices = packet.get("choices", [])
                            if len(choices) > 1:
                                raise ValueError()
                            for choice in choices:
                                if not isinstance(choice, dict):
                                    raise ValueError()
                                if choice.get("index", 0) != 0:
                                    raise ValueError()
                                delta = choice.get("delta", {})
                                if not isinstance(delta, dict) or set(delta) - {
                                    "role",
                                    "content",
                                    "reasoning_content",
                                    "reasoning",
                                    "channel",
                                    "tool_calls",
                                    "function_call",
                                    "refusal",
                                }:
                                    raise ValueError()
                                failure_stage = "refusal_channel"
                                if delta.get("refusal"):
                                    raise ValueError()
                                failure_stage = "reasoning_or_tool_channel"
                                allow_groq_reasoning = (
                                    self.is_groq_cloud
                                    and "gpt-oss" in str(request.model.model_key).lower()
                                )
                                if (
                                    delta.get("tool_calls")
                                    or delta.get("function_call")
                                    or (
                                        not allow_groq_reasoning
                                        and (delta.get("reasoning_content") or delta.get("reasoning"))
                                    )
                                ):
                                    raise ValueError()
                                failure_stage = "delta_format"
                                if delta.get("role") not in (None, "assistant"):
                                    raise ValueError()
                                value = delta.get("content")
                                if value:
                                    if finished is not None or not isinstance(
                                        value, str
                                    ):
                                        raise ValueError()
                                    if not first:
                                        first_deadline.reschedule(None)
                                    first = True
                                    text += value
                                    if (
                                        len(text)
                                        > self.settings.generation_output_chars
                                        or len(text.encode())
                                        > self.settings.generation_output_bytes
                                    ):
                                        raise ProviderError(
                                            ProviderErrorCode.CONTEXT_LIMIT
                                        )
                                    yield TextDelta(
                                        request_id=request.request_id,
                                        sequence=index,
                                        text=value,
                                    )
                                    index += 1
                                if choice.get("finish_reason"):
                                    if finished is not None:
                                        raise ValueError()
                                    failure_stage = "finish_reason"
                                    finished = FinishReason(choice["finish_reason"])
                            failure_stage = "usage_schema"
                            usage = packet.get("usage")
                            if usage:
                                if (
                                    usage["completion_tokens"]
                                    > request.settings.max_output_tokens
                                    or usage["prompt_tokens"]
                                    + request.settings.max_output_tokens
                                    > request.model.loaded_context_tokens
                                ):
                                    raise ProviderError(ProviderErrorCode.CONTEXT_LIMIT)
                                yield UsageEvent(
                                    request_id=request.request_id,
                                    sequence=index,
                                    usage=Usage(
                                        input_tokens=usage["prompt_tokens"],
                                        output_tokens=usage["completion_tokens"],
                                        source="provider",
                                    ),
                                )
                                index += 1
                    failure_stage = "incomplete_sse"
                    parser.finish()
            # A verified non-thinking profile must return final text only.
            clean = text
            if not done or finished is None:
                failure_stage = "missing_terminal"
                raise ValueError()
            if not clean.strip():
                failure_stage = "empty_final_text"
                raise ValueError()
            if any(marker in clean.casefold() for marker in CONTROL_MARKERS):
                failure_stage = "control_marker"
                raise ValueError()
            yield Completed(
                request_id=request.request_id, sequence=index, finish_reason=finished
            )
        except asyncio.CancelledError:
            raise
        except ProviderError:
            raise
        except (httpx.TimeoutException, TimeoutError) as exc:
            error = ProviderError(ProviderErrorCode.TIMEOUT)
            error.diagnostic = ('connect_timeout' if isinstance(exc, httpx.ConnectTimeout)
                else 'inactivity_timeout' if isinstance(exc, httpx.ReadTimeout)
                else 'total_timeout' if total_deadline.expired()
                else 'first_content_timeout' if first_deadline.expired()
                else 'transport_timeout')
            raise error from None
        except (httpx.HTTPError, OSError) as exc:
            error = ProviderError(ProviderErrorCode.UNAVAILABLE)
            error.diagnostic = ('connect_error' if isinstance(exc, httpx.ConnectError)
                else 'read_error' if isinstance(exc, httpx.ReadError) else 'transport_error')
            raise error from None
        except (ValueError, KeyError, TypeError, UnicodeError):
            error = ProviderError(ProviderErrorCode.INVALID_RESPONSE)
            # Internal allowlisted category only, never raw provider values/text.
            # Public API exposes error.code only; synthetic eval may record this.
            error.diagnostic = failure_stage
            raise error from None

    async def generate(self, request, cancellation):
        text = []
        usage = None
        reason = None
        async for event in self.stream(request, cancellation):
            if isinstance(event, TextDelta):
                text.append(event.text)
            elif isinstance(event, UsageEvent):
                usage = event.usage
            elif isinstance(event, Completed):
                reason = event.finish_reason
        return GenerationResult(
            request_id=request.request_id,
            text="".join(text),
            finish_reason=reason,
            usage=usage,
        )
