from appearance.game_engine.game_engine_arc.in_game_time import InGameTime
from my_types import TracebackType

from attrs import define, field

import appearance.protocols as proto
from appearance.graphics.layer_drawers.layers_drawer import LayersDrawer
from appearance.input.keyboard_camera_mover import KeyboardCameraMover
from appearance.input.clicks_catcher import ClicksCatcher
from appearance.input.screenshot_saver import ScreenshotSaver
from map_editor import MapEditor
from statuses import Status, MISSING


@define
class MapEditorScene(proto.Scene):
    @classmethod
    def make(cls,
             camera_mover: KeyboardCameraMover,
             camera_orientation: proto.CameraOrientation,
             screenshot_saver: ScreenshotSaver,
             input_state: proto.InputState,
             in_game_time: InGameTime,
             map_editor: MapEditor,
             mouse_movement_observer: proto.MouseMovementObserver,
             layers: list[proto.LayerHolder]) -> "MapEditorScene":
        return cls(camera_mover,
                   camera_orientation,
                   screenshot_saver,
                   ClicksCatcher(layers),
                   input_state,
                   in_game_time,
                   map_editor,
                   mouse_movement_observer,
                   LayersDrawer(layers[::-1]))

    _camera_mover: KeyboardCameraMover
    _camera_orientation: proto.CameraOrientation
    _screenshot_saver: ScreenshotSaver
    _clicks_catcher: ClicksCatcher
    _input_state: proto.InputState
    _in_game_time: InGameTime
    _map_editor: MapEditor
    _mouse_movement_observer: proto.MouseMovementObserver
    _layers: LayersDrawer
    _next_scene: proto.Scene | Status = field(init=False, default=MISSING)

    def next(self) -> proto.Scene | Status:
        return self._next_scene

    def update(self) -> None:
        self._in_game_time.update(self._input_state.dt)
        self._map_editor.update()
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
        return self

    def __exit__(self, exc_type: type[BaseException], exc_val: BaseException, exc_tb: TracebackType) -> bool | None:
        return None
