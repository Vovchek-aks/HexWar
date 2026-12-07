from appearance.audio.sound.sounds_loader import SoundsLoader
from appearance.game_engine.game_engine_arc.in_game_time import InGameTime
from my_types import TracebackType

from attrs import define, field

import appearance.protocols as proto
from appearance.graphics.layer_drawers.layers_drawer import LayersDrawer
from appearance.input.keyboard_camera_mover import KeyboardCameraMover
from appearance.input.clicks_catcher import ClicksCatcher
from appearance.input.screenshot_saver import ScreenshotSaver
from statuses import Status, MISSING


@define
class PlayersSelectionScene(proto.Scene):
    @classmethod
    def make(cls,
             camera_mover: KeyboardCameraMover,
             mouse_movement_observer: proto.MouseMovementObserver,
             camera_orientation: proto.CameraOrientation,
             screenshot_saver: ScreenshotSaver,
             in_game_time: InGameTime,
             input_state: proto.InputState,
             layers: list[proto.LayerHolder]) -> "PlayersSelectionScene":
        return cls(camera_mover,
                   mouse_movement_observer,
                   camera_orientation,
                   screenshot_saver,
                   ClicksCatcher(layers),
                   in_game_time,
                   input_state,
                   LayersDrawer(layers[::-1]))

    _camera_mover: KeyboardCameraMover
    _mouse_movement_observer: proto.MouseMovementObserver
    _camera_orientation: proto.CameraOrientation
    _screenshot_saver: ScreenshotSaver
    _clicks_catcher: ClicksCatcher
    _in_game_time: InGameTime
    _input_state: proto.InputState
    _layers: LayersDrawer
    _music: proto.SoundPlayer = field(factory=lambda: SoundsLoader.from_meta().load_player_selection_music())
    _next_scene: proto.Scene | Status = field(init=False, default=MISSING)

    def next(self) -> proto.Scene | Status:
        return self._next_scene

    def update(self) -> None:
        self._in_game_time.update(self._input_state.dt)
        self._camera_mover.update(self._input_state.last_frame_mouse_wheel_delta,
                                  self._input_state.pressed_keys,
                                  self._input_state.dt)
        self._camera_orientation.update()
        self._screenshot_saver.update(self._input_state.pressed_keys)
        self._clicks_catcher.update(self._input_state.last_frame_clicks)
        self._mouse_movement_observer.update(self._input_state.mouse_position)

    def draw(self) -> None:
        self._layers.draw(self._input_state.mouse_position)

    def switch_to(self, scene: proto.Scene) -> None:
        self._next_scene = scene

    def __enter__(self) -> proto.Scene:
        self._music.play()
        return self

    def __exit__(self, exc_type: type[BaseException], exc_val: BaseException, exc_tb: TracebackType) -> bool | None:
        self._music.stop()
        return None
