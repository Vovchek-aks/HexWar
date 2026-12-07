import pygame as pg


class Vector2(pg.Vector2):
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
    def normalized(self) -> "Vector2":
        return self.normalize()

    @property
    def length(self) -> float:
        return super().length()

    def with_x(self, x: float) -> "Vector2":
        return type(self)(x, self.y)

    def with_y(self, y: float) -> "Vector2":
        return type(self)(self.x, y)

    def __hash__(self) -> int:
        return hash(self.tuple)

    def __str__(self) -> str:
        return f"{type(self).__name__}({self.x}, {self.y})"

    def __repr__(self) -> str:
        return str(self)
