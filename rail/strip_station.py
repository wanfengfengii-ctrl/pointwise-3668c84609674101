from .arena import Arena
from .board import Board
from .device import DeviceWrite
from .extent import Extent, check_count
from .strip_decode import prepare


class StripStation:
    def __init__(self, take):
        self._arena = Arena()
        self.board = Board(self._arena, take)
        self._write = None
        self._receipt = None
        self._sealed = False

    def begin(self, pages):
        check_count(pages)
        if self._write is not None:
            return False
        self.board.reset()
        self._write = DeviceWrite(self._arena, Extent(0, pages))
        self._receipt = None
        self._sealed = False
        return True

    def feed(self, fragment):
        write = self._write
        if write is None:
            raise RuntimeError('no active transfer')
        was_complete = write.complete
        write.feed(fragment)
        if write.complete and not was_complete:
            try:
                frame = self._arena.window(0, write.extent.size)
                self._receipt, self._sealed = prepare(frame, self._arena)
            except ValueError:
                return
            self.board.stage(self._receipt.sample_count)

    def finish(self):
        if self._write is None:
            raise RuntimeError('no active transfer')
        valid = self._write.complete and self._sealed
        self._write = None
        return self._receipt if valid else None
