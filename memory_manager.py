import random

class MemoryManager:
    def __init__(self, total_frames=8, page_size=1, replacement_policy="FIFO"):
        self.total_frames = total_frames
        self.page_size = page_size
        self.frames = [None] * total_frames  # memory slots
        self.replacement_policy = replacement_policy
        self.page_table = {}  # {pid: [page1, page2, ...]}
        self.page_queue = []  # used for FIFO
        self.usage_tracker = {}  # used for LRU

    def access_page(self, pid, page_num):
        page_id = (pid, page_num)
        if page_id in self.frames:
            print(f"Page {page_id} is already in memory.")
            if self.replacement_policy == "LRU":
                self.usage_tracker[page_id] = self._get_timestamp()
            return

        # Page fault
        print(f"Page fault! Loading page {page_id} into memory.")
        self._handle_page_fault(page_id)

    def _handle_page_fault(self, page_id):
        if None in self.frames:
            index = self.frames.index(None)
            self.frames[index] = page_id
        else:
            if self.replacement_policy == "FIFO":
                evicted = self.page_queue.pop(0)
            elif self.replacement_policy == "LRU":
                evicted = min(self.usage_tracker, key=self.usage_tracker.get)
                self.usage_tracker.pop(evicted)
            else:
                raise ValueError("Unknown replacement policy")
            evicted_index = self.frames.index(evicted)
            print(f"Evicting page {evicted}")
            self.frames[evicted_index] = page_id

        self.page_queue.append(page_id)
        if self.replacement_policy == "LRU":
            self.usage_tracker[page_id] = self._get_timestamp()

    def _get_timestamp(self):
        from time import time
        return time()

    def print_status(self):
        print("Current memory frames:")
        for i, page in enumerate(self.frames):
            print(f"Frame {i}: {page}")
