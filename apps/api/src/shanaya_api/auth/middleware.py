class PrivateResponseMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        async def private_send(message):
            if message["type"] == "http.response.start":
                headers = [(key, value) for key, value in message.get("headers", []) if key.lower() != b"cache-control"]
                stream=any(key.lower()==b"content-type" and value.startswith(b"text/event-stream") for key,value in headers)
                headers.extend([(b"cache-control", b"no-store, no-transform" if stream else b"no-store"), (b"referrer-policy", b"no-referrer")])
                message["headers"] = headers
            await send(message)
        await self.app(scope, receive, private_send)


class BoundedBodyMiddleware:
    """Bound JSON buffering before framework parsing, including chunked bodies."""
    def __init__(self, app, maximum=65536):
        self.app, self.maximum = app, maximum

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] not in {'POST', 'PATCH', 'DELETE'}:
            return await self.app(scope, receive, send)
        import asyncio
        from shanaya_api.core.errors import error_response
        chunks, total = [], 0
        try:
            async with asyncio.timeout(10):
                while True:
                    message = await receive()
                    if message['type'] == 'http.disconnect':
                        return
                    total += len(message.get('body', b''))
                    if total > self.maximum:
                        return await error_response(413, 'request_too_large', 'Request body is too large.')(scope, receive, send)
                    chunks.append(message)
                    if not message.get('more_body', False):
                        break
        except TimeoutError:
            return await error_response(408, 'request_timeout', 'Request body timed out.')(scope, receive, send)
        index = 0
        async def buffered():
            nonlocal index
            if index < len(chunks):
                value = chunks[index]; index += 1
                return value
            return await receive()
        await self.app(scope, buffered, send)
