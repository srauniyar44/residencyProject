
import threading
import time
import random

class ProducerConsumer:
    def __init__(self, buffer_size=5):
        self.buffer = []
        self.buffer_size = buffer_size
        self.mutex = threading.Semaphore(1)
        self.empty = threading.Semaphore(buffer_size)
        self.full = threading.Semaphore(0)
        self.running = True

    def produce(self):
        while self.running:
            item = random.randint(1, 100)
            self.empty.acquire()
            self.mutex.acquire()
            self.buffer.append(item)
            print(f"Produced: {item} | Buffer: {self.buffer}")
            self.mutex.release()
            self.full.release()
            time.sleep(random.uniform(0.5, 2))

    def consume(self):
        while self.running:
            self.full.acquire()
            self.mutex.acquire()
            item = self.buffer.pop(0)
            print(f"Consumed: {item} | Buffer: {self.buffer}")
            self.mutex.release()
            self.empty.release()
            time.sleep(random.uniform(0.5, 2))

    def start(self):
        t1 = threading.Thread(target=self.produce, daemon=True)
        t2 = threading.Thread(target=self.consume, daemon=True)
        t1.start()
        t2.start()
