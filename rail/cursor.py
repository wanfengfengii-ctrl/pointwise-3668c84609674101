from .extent import PAGE


class Cursor:
    def __init__(self, arena, original):
        self._arena = arena
        self._original = original
        self._physical = {page: page for page in original.extent.pages()}
        self._consumed = 0
        self._closed = False

    @property
    def receipt(self):
        return self._original.receipt

    @property
    def closed(self):
        return self._closed

    def pinned_pages(self):
        if self.closed or self._consumed == self._original.length:
            return ()
        start, _ = self._original.portion(self._consumed, 1)
        last, _ = self._original.portion(self._original.length - 1, 1)
        return tuple(self._physical[page] for page in range(start // PAGE, last // PAGE + 1))

    def relocate(self, moves):
        for logical, physical in self._physical.items():
            self._physical[logical] = moves.get(physical, physical)

    def read(self, limit):
        if self.closed:
            raise RuntimeError('review is closed')
        if type(limit) is not int or limit <= 0:
            raise ValueError('positive byte limit required')
        start, length = self._original.portion(self._consumed, limit)
        if not length:
            return b''
        page, offset = divmod(start, PAGE)
        raw = self._arena.read(self._physical[page] * PAGE + offset, length)
        self._consumed += length
        return raw

    def close(self):
        self._closed = True
