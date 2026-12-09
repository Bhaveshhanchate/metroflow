import cv2
import threading
import time

class LatestFrame:
    def __init__(self, source):
        self.cap = cv2.VideoCapture(source)
        self.lock = threading.Lock()
        self.stopped = threading.Event()
        self.frame = None
        self.sequence = 0
        self.last_read = 0
        self.failed = False
        self.thread = threading.Thread(target=self.update, daemon=True)
        self.thread.start()

    def update(self):
        try:
            while not self.stopped.is_set():
                ret, frame = self.cap.read()

                with self.lock:
                    if not ret:
                        self.failed = True
                        self.frame = None
                        break

                    self.frame = frame
                    self.sequence += 1
        finally:
            self.cap.release()

    def read(self):
        deadline = time.monotonic() + 5

        while time.monotonic() < deadline:
            with self.lock:
                if self.failed or self.stopped.is_set():
                    return False, None

                if self.frame is not None and self.sequence != self.last_read:
                    self.last_read = self.sequence
                    return True, self.frame.copy()

            time.sleep(0.01)

        return False, None

    def isOpened(self):
        with self.lock:
            return not self.failed and not self.stopped.is_set()

    def release(self):
        self.stopped.set()
        self.thread.join(timeout=6)
