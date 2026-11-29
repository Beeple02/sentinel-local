"""Dependency-free constant-velocity Kalman filter for box center and size."""


class Kalman:
    def __init__(self, x: float, y: float, width: float = 0.0, height: float = 0.0):
        self._position = [float(x), float(y), float(width), float(height)]
        self._last_measurement = list(self._position)
        self._velocity = [0.0, 0.0, 0.0, 0.0]
        self._variance = [16.0, 16.0, 25.0, 25.0]
        self._velocity_variance = [4.0, 4.0, 4.0, 4.0]
        self._dt = 1.0

    @property
    def x(self):
        return self._position[0]

    @property
    def y(self):
        return self._position[1]

    @property
    def width(self):
        return max(0.0, self._position[2])

    @property
    def height(self):
        return max(0.0, self._position[3])

    @property
    def vx(self):
        return self._velocity[0]

    @property
    def vy(self):
        return self._velocity[1]

    @property
    def vwidth(self):
        return self._velocity[2]

    @property
    def vheight(self):
        return self._velocity[3]

    @property
    def box(self):
        return (self.x, self.y, self.width, self.height)

    def predict(self, dt: float = 1.0):
        self._dt = max(0.0, min(float(dt), 2.0))
        for i in range(4):
            self._position[i] += self._velocity[i] * self._dt
            self._variance[i] += self._velocity_variance[i] * self._dt**2 + 2.0
            self._velocity_variance[i] += 0.2
        return self.x, self.y

    def update(self, x: float, y: float, width=None, height=None):
        measurement = [
            float(x),
            float(y),
            self.width if width is None else float(width),
            self.height if height is None else float(height),
        ]
        noise = (9.0, 9.0, 16.0, 16.0)
        for i in range(4):
            residual = measurement[i] - self._position[i]
            measurement_delta = measurement[i] - self._last_measurement[i]
            gain = self._variance[i] / (self._variance[i] + noise[i])
            self._position[i] += gain * residual
            if self._dt > 0:
                measured_velocity = measurement_delta / self._dt
                self._velocity[i] = 0.65 * self._velocity[i] + 0.35 * measured_velocity
            self._variance[i] *= 1.0 - gain
            self._last_measurement[i] = measurement[i]
        return self.x, self.y
