class Board:
    def __init__(self, arena, take):
        self._arena = arena
        self._take = take
        self.reset()

    def reset(self):
        self.ready = False
        self._samples = 0

    def stage(self, sample_count):
        self._samples = sample_count

    def sent(self):
        if not self.ready:
            self.ready = True
            self._take(self._arena.window(0, 2 * self._samples).toreadonly())
