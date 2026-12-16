"""Bounded UTF-8 SSE framing shared by provider parsing and transport tests."""

import codecs


class SSEDecoder:
    def __init__(self, maximum=65536):
        self.decoder = codecs.getincrementaldecoder("utf-8")("strict")
        self.buffer = ""
        self.data = []
        self.event = ""
        self.maximum = maximum

    def feed(self, chunk: bytes):
        self.buffer += self.decoder.decode(chunk)
        result = []
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            if len(line.encode()) > self.maximum:
                raise ValueError("SSE line exceeds limit")
            line = line.removesuffix("\r")
            if not line:
                if self.data:
                    result.append((self.event, "\n".join(self.data)))
                self.data = []
                self.event = ""
            elif line.startswith("data:"):
                self.data.append(line[5:].removeprefix(" "))
            elif line.startswith("event:"):
                self.event = line[6:].strip()
            if sum(len(v.encode()) for v in self.data) > self.maximum:
                raise ValueError("SSE event exceeds limit")
        if len(self.buffer.encode()) > self.maximum:
            raise ValueError("SSE frame exceeds limit")
        return result

    def finish(self):
        tail = self.decoder.decode(b"", final=True)
        if tail or self.buffer.strip() or self.data:
            raise ValueError("Incomplete SSE event")
