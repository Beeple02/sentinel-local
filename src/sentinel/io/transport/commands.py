"""Authenticated ZMQ PUSH/PULL channel for console-to-node commands."""

import msgpack
import zmq

from .protocol import pack, unpack


class CommandServer:
    def __init__(self, endpoint, auth_key=None):
        self.auth_key = auth_key
        self.socket = zmq.Context.instance().socket(zmq.PULL)
        self.socket.setsockopt(zmq.LINGER, 0)
        self.socket.bind(endpoint)

    def receive(self):
        try:
            return unpack(self.socket.recv(zmq.NOBLOCK), self.auth_key)
        except zmq.Again:
            return None
        except (ValueError, TypeError, UnicodeDecodeError, msgpack.UnpackException, zmq.ZMQError):
            return None

    def close(self):
        self.socket.close(linger=0)


class CommandClient:
    def __init__(self, endpoint, auth_key=None):
        self.auth_key = auth_key
        self.socket = zmq.Context.instance().socket(zmq.PUSH)
        self.socket.setsockopt(zmq.LINGER, 1000)
        self.socket.connect(endpoint)

    def send(self, command):
        try:
            self.socket.send(pack(command, self.auth_key), flags=zmq.NOBLOCK)
        except zmq.Again:
            return False
        return True

    def close(self):
        self.socket.close(linger=1000)
