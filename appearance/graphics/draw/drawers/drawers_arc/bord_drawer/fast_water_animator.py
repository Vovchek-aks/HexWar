import math

from attrs import frozen
import arcade as arc
import random
import numpy as np

from appearance.graphics.colors import HIGHLIGHTED_WATER, WATER, SHORE
from color import Color
from mathematics.vector import Vector2Int
from my_random import temporarily_seed
import appearance.protocols as proto
from timer import Timer

# https://www.desmos.com/calculator/ks2vewqatg

PERIOD_1_RANGE = 2.5, 5
PERIOD_2_RANGE = 10, 60
AMPLITUDE_RANGE = .5, 1


@frozen
class WaterAnimator(proto.WaterAnimator):
    @classmethod
    def make(cls, sprite_at: dict[Vector2Int, arc.Sprite]) -> proto.WaterAnimator:
        index_of = {coord: index for index, coord in enumerate(sprite_at)}
        base_colors = np.zeros((len(sprite_at), 3), dtype=np.float32)
        highlighted_colors = np.zeros_like(base_colors, dtype=np.float32)
        frequencies1 = np.zeros(len(sprite_at), dtype=np.float32)
        frequencies2 = np.zeros(len(sprite_at), dtype=np.float32)
        quarter_amplitudes = np.zeros(len(sprite_at), dtype=np.float32)
        phase_dashes = np.zeros(len(sprite_at), dtype=np.float32)
        for index, sprite in enumerate(sprite_at.values()):
            base_colors[index] = sprite.color.rgb
            highlighted_colors[index] = (WATER.lerp(SHORE, .3)
                                         if Color.make(sprite.color).brightness > WATER.brightness * 1.1 else
                                         HIGHLIGHTED_WATER).rgb
            with temporarily_seed(index):
                quarter_amplitudes[index] = random.uniform(*AMPLITUDE_RANGE) / 4
                frequencies1[index] = math.tau / random.uniform(*PERIOD_1_RANGE)
                frequencies2[index] = math.tau / random.uniform(*PERIOD_2_RANGE)
                phase_dashes[index] = random.uniform(0, 1) * math.tau - math.pi / 2

        return cls(list(sprite_at.values()), index_of, np.zeros_like(base_colors, dtype=np.float32),
                   np.zeros_like(base_colors, dtype=np.float32),
                   base_colors, highlighted_colors, frequencies1,
                   frequencies2, quarter_amplitudes, phase_dashes,
                   np.zeros(len(sprite_at)))

    _sprites: list[arc.Sprite]
    _index_of: dict[Vector2Int, int]
    _colors: np.ndarray
    _colors2: np.ndarray
    _base_colors: np.ndarray
    _highlighted_colors: np.ndarray
    _frequencies1: np.ndarray
    _frequencies2: np.ndarray
    _quarter_amplitudes: np.ndarray
    _phase_dashes: np.ndarray
    _ratios: np.ndarray

    def update_all(self, time: float) -> None:
        self._update_colors(time)
        for index in range(len(self._sprites)):
            self._update_sprite_at(index)

    def update_cell_at(self, coord: Vector2Int, time: float) -> None:
        self._update_sprite_at(self._index_of[coord])

    def _update_sprite_at(self, index: int) -> None:
        self._sprites[index].color = Color(int(self._colors[index, 0]),
                                           int(self._colors[index, 1]),
                                           int(self._colors[index, 2]))

    def _update_colors(self, time: float) -> None:
        quarter_amplitude = self._quarter_amplitudes
        frequency_1 = self._frequencies1
        frequency_2 = self._frequencies2
        phase_dash = self._phase_dashes
        ratios = self._ratios
        colors = self._colors
        colors2 = self._colors2

        np.multiply(frequency_2, time, out=ratios)
        np.add(ratios, phase_dash, out=ratios)
        np.sin(ratios, out=ratios)
        np.add(ratios, 1, out=ratios)
        np.multiply(ratios, quarter_amplitude, out=ratios)
        np.multiply(frequency_1, time, out=colors2[:, 0])
        np.sin(colors2[:, 0], out=colors2[:, 0])
        np.multiply(ratios, colors2[:, 0], out=ratios)
        np.add(ratios, quarter_amplitude, out=ratios)
        np.add(ratios, quarter_amplitude, out=ratios)
        np.multiply(ratios[:, np.newaxis], self._highlighted_colors, out=colors)
        np.subtract(1, ratios, out=ratios)
        np.multiply(ratios[:, np.newaxis], self._base_colors, out=colors2)
        np.add(colors2, colors, colors)
