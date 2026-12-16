from shanaya_api.inference.contracts import Cancellation, GenerationRequest, ProviderError, ProviderErrorCode


class DisabledInferenceAdapter:
    async def capabilities(self):
        return ()

    async def generate(self, request: GenerationRequest, cancellation: Cancellation):
        cancellation.check()
        raise ProviderError(ProviderErrorCode.DISABLED)

    async def stream(self, request: GenerationRequest, cancellation: Cancellation):
        cancellation.check()
        raise ProviderError(ProviderErrorCode.DISABLED)
        yield  # An async iterator by contract; no content can be emitted.
