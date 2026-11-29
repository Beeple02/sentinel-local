"""Bounded incremental PID controller for a pan/tilt camera mount."""

import math


class SweepController:
    """Slow bounded triangular pan sweep used when no target is locked."""

    def __init__(self, limits=(10.0, 170.0), rate=5.0, pan=90.0, tilt=90.0):
        self.minimum, self.maximum = map(float, limits)
        self.rate = float(rate)
        if (
            not math.isfinite(self.minimum)
            or not math.isfinite(self.maximum)
            or not math.isfinite(self.rate)
            or self.minimum >= self.maximum
            or self.rate <= 0
        ):
            raise ValueError("sweep limits must be ordered and rate must be positive")
        self.pan = max(self.minimum, min(self.maximum, float(pan)))
        self.tilt = max(self.minimum, min(self.maximum, float(tilt)))
        self.direction = 1
        self.last_command = None

    def update(self, dt):
        dt = max(0.0, min(float(dt), 1.0))
        self.pan += self.direction * self.rate * dt
        if self.pan >= self.maximum:
            self.pan = self.maximum
            self.direction = -1
        elif self.pan <= self.minimum:
            self.pan = self.minimum
            self.direction = 1
        command = (round(self.pan), round(self.tilt))
        if command == self.last_command:
            return None
        self.last_command = command
        return command


class PanTiltController:
    def __init__(
        self,
        pan=90.0,
        tilt=90.0,
        limits=(10.0, 170.0),
        max_rate=35.0,
        kp=0.35,
        ki=0.015,
        kd=0.02,
        fov_h=70.0,
        fov_v=43.0,
    ):
        self.pan = float(pan)
        self.tilt = float(tilt)
        self.minimum, self.maximum = limits
        self.max_rate = max_rate
        self.kp, self.ki, self.kd = kp, ki, kd
        self.fov_h, self.fov_v = fov_h, fov_v
        self.integral = [0.0, 0.0]
        self.previous_error = [0.0, 0.0]
        self.last_command = (round(self.pan), round(self.tilt))

    def update(self, x, y, width, height, dt):
        dt = max(0.001, min(float(dt), 0.25))
        azimuth = (x - width / 2) / width * self.fov_h
        elevation = (height / 2 - y) / height * self.fov_v
        output = []
        for index, error in enumerate((azimuth, elevation)):
            self.integral[index] = max(-30.0, min(30.0, self.integral[index] + error * dt))
            derivative = (error - self.previous_error[index]) / dt
            output.append(self.kp * error + self.ki * self.integral[index] + self.kd * derivative)
            self.previous_error[index] = error
        step = self.max_rate * dt
        self.pan = max(self.minimum, min(self.maximum, self.pan + max(-step, min(step, output[0]))))
        self.tilt = max(
            self.minimum, min(self.maximum, self.tilt + max(-step, min(step, output[1])))
        )
        command = (round(self.pan), round(self.tilt))
        if command == self.last_command:
            return None
        self.last_command = command
        return command
