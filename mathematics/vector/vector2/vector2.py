import math
from typing import Iterator

from attrs import frozen


@frozen
class Vector2:
    @classmethod
    def zero(cls) -> "Vector2":
        return cls(0, 0)

    @classmethod
    def right(cls, length: float = 1) -> "Vector2":
        return cls(length, 0)

    @classmethod
    def up(cls, length: float = 1) -> "Vector2":
        return cls(0, length)

    @classmethod
    def ones(cls) -> "Vector2":
        return cls(1, 1)

    @property
    def tuple(self) -> tuple[float, float]:
        return self.x, self.y

    @property
    def perpendicular(self) -> "Vector2":
        return Vector2(-self.y, self.x)

    @property
    def inversed(self) -> "Vector2":
        return self * -1

    @property
    def normalized(self) -> "Vector2":
        return self * (1 / self.length)

    @property
    def length(self) -> float:
        return (self.x ** 2 + self.y ** 2) ** .5

    @property
    def x(self) -> float:
        return self._x

    @property
    def y(self) -> float:
        return self._y

    _x: float
    _y: float

    def with_x(self, x: float) -> "Vector2":
        return type(self)(x, self.y)

    def with_y(self, y: float) -> "Vector2":
        return type(self)(self.x, y)

    def dot(self, other: "Vector2") -> float:
        return self.x * other.x + self.y * other.y

    def angle_to(self, other: "Vector2") -> float:
        return math.degrees(math.acos(self.normalized.dot(other.normalized)))

    def rotate(self, angle: float) -> "Vector2":
        sin = math.sin(math.radians(angle))
        cos = math.cos(math.radians(angle))
        return Vector2(cos * self.x - sin * self.y,
                       sin * self.x + cos * self.y)

    def __add__(self, other: "Vector2") -> "Vector2":
        return type(self)(self.x + other.x, self.y + other.y)

    def __sub__(self, other: "Vector2") -> "Vector2":
        return self + -other

    def __mul__(self, number: float) -> "Vector2":
        return type(self)(self.x * number, self.y * number)

    def __rmul__(self, number: float) -> "Vector2":
        return self * number

    def __truediv__(self, number: float) -> "Vector2":
        return self * (1 / number)

    def __neg__(self) -> "Vector2":
        return self.inversed

    def __iter__(self) -> Iterator[float]:
        return iter(self.tuple)

    def __getitem__(self, item) -> float:
        return self.tuple[item]

    def __bool__(self) -> bool:
        return bool(self.x or self.y)

    def __hash__(self) -> int:
        return hash(self.tuple)

    def __str__(self) -> str:
        return f"{type(self).__name__}({self.x}, {self.y})"

    def __repr__(self) -> str:
        return str(self)
