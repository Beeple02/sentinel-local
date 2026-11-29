import logging

import msgpack
import zmq

from .protocol import unpack

log = logging.getLogger(__name__)


class Subscriber:
    def __init__(self, endpoint="tcp://127.0.0.1:5556", topics=("frame",), auth_key=None):
        self.auth_key = auth_key
        self.socket = zmq.Context.instance().socket(zmq.SUB)
        self.socket.setsockopt(zmq.RCVHWM, 1)
        self.socket.setsockopt(zmq.LINGER, 0)
        self.socket.connect(endpoint)
        self.socket.setsockopt(zmq.RCVTIMEO, 1000)
        for topic in topics:
            self.socket.setsockopt(zmq.SUBSCRIBE, topic.encode())

    def recv(self):
        try:
            topic, payload = self.socket.recv_multipart()
            try:
                return topic.decode(), unpack(payload, self.auth_key)
            except (ValueError, TypeError, UnicodeDecodeError, msgpack.UnpackException) as exc:
                log.warning("Rejected invalid transport message: %s", exc)
                return None, None
        except zmq.Again:
            return None, None

    def close(self):
        self.socket.close(linger=0)
