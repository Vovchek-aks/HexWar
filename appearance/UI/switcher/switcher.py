from typing import Callable

from attrs import define, field

import appearance.protocols as proto
from appearance.layer import Layer, LayerBuilder
from mathematics.rectangle import Rectangle
from mathematics.vector import Vector2


@define(hash=True)
class SwitcherUi(proto.ElementUi):
    _element: proto.ElementUi = field(hash=False)
    _need_to_draw: Callable[[], bool]
    _layer: proto.Layer = field(init=False, factory=Layer.empty, hash=False)
    _id = field(init=False, hash=True)

    def __attrs_post_init__(self) -> None:
        def draw(mouse_position: Vector2) -> None:
            if self._need_to_draw():
                self._element.layer.draw(mouse_position)

        self._layer = (LayerBuilder()
                       .like(self._element.layer)
                       .set_draw_function(draw)
                       .build())
        self._id = id(self)

    @property
    def rectangle(self) -> Rectangle:
        return self._element.rectangle

    @property
    def layer(self) -> proto.Layer:
        return self._layer

    def set_rectangle(self, rectangle: Rectangle) -> None:
        self._element.set_rectangle(rectangle)
