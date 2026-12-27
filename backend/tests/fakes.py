"""Shared by the router tests."""


class FakeRelay:
    """Stands in for DuplexRelay: ready at once, and accepts all audio."""

    def __init__(self, cfg, prompt, callbacks):
        self.cb = callbacks

    async def start(self):
        pass

    def feed(self, data):
        return True

    async def close(self):
        pass
