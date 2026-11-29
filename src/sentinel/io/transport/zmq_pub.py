import zmq

from .protocol import pack


class Publisher:
    def __init__(self, endpoint="tcp://127.0.0.1:5556", auth_key=None):
        self.auth_key = auth_key
        self.ctx = zmq.Context.instance()
        self.socket = self.ctx.socket(zmq.PUB)
        self.socket.setsockopt(zmq.SNDHWM, 1)
        self.socket.setsockopt(zmq.LINGER, 0)
        self.socket.bind(endpoint)

    def send(self, topic, payload):
        self.socket.send_multipart([topic.encode(), pack(payload, self.auth_key)])

    def close(self):
        self.socket.close(linger=0)
