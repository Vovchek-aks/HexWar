from screeninfo import get_monitors

from mathematics.vector import Vector2Int


def get_screen_shape() -> Vector2Int:
    monitor = get_monitors()[0]
    return Vector2Int(monitor.width, monitor.height)
