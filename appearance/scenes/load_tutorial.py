from typing import Callable, Iterator

from attrs import frozen

from appearance.UI.drawer import UiDrawer
from appearance.UI.game_ui_layer_maker import GameUiLayerMaker
from appearance.UI.pause_menu_ui_layer_maker import PauseMenuUiLayerMaker
from appearance.animations.moves_animators_switcher import MovesAnimatorsSwitcher
from appearance.animations.to_target_orientation_camera_mover import ToTargetOrientationCameraMover
from appearance.animations.turn_pass_animator import TurnPassAnimator
from appearance.audio.music.music_player import MusicPlayer
from appearance.audio.sound.figure_selection.figures_sounds import FiguresSounds
from appearance.audio.sound.figure_selection.on_figure_was_clicked_sound_player import OnFigureWasClickedSoundPlayer
from appearance.camera_mover import CameraMover
from appearance.game_engine.game_engine_arc.frame_drawer import FrameDrawer
from appearance.game_engine.game_engine_arc.in_game_time import InGameTime
from appearance.game_engine.game_engine_arc.input_state import InputState
from appearance.game_engine.game_engine_arc.updater import Updater
from appearance.animations.moves_animator import MovesAnimator
from appearance.graphics.camera.camera import CachedCamera, Camera
from appearance.graphics.camera.camera_orientation import CameraOrientation, ReadonlyCameraOrientation
from appearance.graphics.draw import DrawMaker
from appearance.graphics.draw.drawers.drawers_arc.background_drawer import BackgroundDrawer
from appearance.graphics.draw.drawers.drawers_arc.bord_drawer.annexation_hatching_map_updater import \
    AnnexationHatchingMapUpdater
from appearance.graphics.draw.drawers.drawers_arc.bord_drawer.hatching_map import HatchingMap
from appearance.graphics.draw.drawers.drawers_arc.bord_drawer.fast_water_animator import WaterAnimator
from appearance.graphics.draw.drawers.drawers_arc.camera_assistant_arc import CameraAssistant
from appearance.graphics.layer_drawers.board_drawable_layer import BoardDrawableLayer
from appearance.graphics.layer_drawers.whole_screen_drawable_layer import WholeScreenDrawableLayer
from appearance.input.keyboard_camera_mover import KeyboardCameraMover
from appearance.input.cell_selector import CellSelector
from appearance.input.clicks_catcher.layers.board_layer import BoardLayer
from appearance.input.clicks_catcher.layers.whole_screen_layer import WholeScreenLayer
from appearance.input.mouse_movement_observer import MouseMovementObserver
from appearance.input.moves_inputer import MovesInputer
from appearance.input.moves_inputer.actions_reader import InputActionsReader
from appearance.input.moves_inputer.input_actions import ButtonPressAction
from appearance.input.moves_inputer.multiple_relocations_reader import MultipleRelocationsReader
from appearance.input.pause_menu_opener import EscapePressHandler
from appearance.input.screenshot_saver import ScreenshotSaver
from appearance.input.under_cursor_cell_getter import UnderCursorCellGetter
from appearance.language import Language
from appearance.layer import Layer
from appearance.scenes.cursor_layer import get_cursor_layer
from appearance.scenes.game_scene import GameScene
from appearance.scenes.game_with_pause_scene import GameWithPauseScene
from appearance.scenes.loading_scene import LoadingScene
from appearance.scenes.pause_menu import PauseMenu
from appearance.settings import Settings
from core.annexation_map.annexation_map import AnnexationMap
from core.annexation_map.annexation_map_updater import AnnexationMapUpdater
from core.cells_changes_observer import CellsChangesObserver
from core.player.inputers.bot_player_inputer import BotPlayerInputer
from core.player.inputers.wants_to_be_event_player_inputer import WantsToBeEventPlayerInputer
from core.moves_maker import MovesMaker
from core.player.inputers.event_player_inputer import EventPlayerInputerBuilder
from core.player.players_moves_maker import players_moves_maker
from core.game_rules.game_rules_applier import GameRulesApplier
from core.protocols import GameSession, Player
from files import read_finished_levels, increment_finished_levels
from game_session_saver import GameSessionLoader, TUTORIAL_MAP_PREFIX, GameSessionSaver, TEMP_FILE
from mathematics.vector import Vector2Int
from my_types import combine
from observer import Event
from appearance.game_engine.game_engine_arc.window import Window
import appearance.protocols as proto
from statuses import Status, MISSING
from appearance.graphics.colors import PAUSE_MENU_BACKGROUND
from timer import Timer


def load_tutorial(window: Window,
                  make_session: Callable[[], GameSession],
                  tutorial_index: int,
                  ups: int,
                  is_reloading: bool = False) -> Iterator[proto.Scene | Status]:
    window.set_mouse_visible(False)

    screen_shape = Settings.open().screen_shape
    language = Language.from_meta()

    yield language.get_map_loading_message()
    session = make_session()

    yield language.get_intermediate_preparing_message()
    screenshot_saver = ScreenshotSaver()

    in_game_time = InGameTime()
    camera_orientation = CameraOrientation.for_board(session.board)
    camera = CachedCamera.make(Camera(screen_shape.as_vector2, ReadonlyCameraOrientation(camera_orientation)))
    keyboard_camera_mover = KeyboardCameraMover(camera_orientation)
    to_target_camera_mover = ToTargetOrientationCameraMover(camera_orientation, in_game_time)
    camera_mover = CameraMover(keyboard_camera_mover, to_target_camera_mover)

    hovered_cell_getter = UnderCursorCellGetter(camera, session.board)

    board_layer = BoardLayer(hovered_cell_getter)
    null_layer = WholeScreenLayer()

    button_press_action_happened = Event[ButtonPressAction, None]()
    actions_reader = InputActionsReader.make(board_layer,
                                             null_layer,
                                             button_press_action_happened.subscriber)

    moves_maker = MovesMaker(session)

    cell_changed_figure = Event[Vector2Int, None]()
    cell_changed_owner = Event[Vector2Int, None]()
    session.figures.figure_was_added_at.subscribe(lambda _, coord: cell_changed_figure.invoke(coord))
    session.figures.figure_was_removed.subscribe(lambda _, coord: cell_changed_figure.invoke(coord))
    session.figures.figure_was_converted.subscribe(lambda _, __, coord: cell_changed_figure.invoke(coord))
    session.figures.figure_was_moved.subscribe(lambda _, coord, __: cell_changed_figure.invoke(coord))
    session.figures.figure_was_moved.subscribe(lambda _, __, coord: cell_changed_figure.invoke(coord))
    cells_change_observer = CellsChangesObserver.make([moves_maker.cell_changed_owner, cell_changed_owner.subscriber],
                                                      [cell_changed_figure.subscriber])

    cells_change_observer.cell_changed_figure.subscribe(lambda coord: session.cells.update(session.board[coord]))
    cells_change_observer.cell_changed_owner.subscribe(lambda coord: session.cells.update(session.board[coord]))

    figures_sounds = FiguresSounds.load()
    OnFigureWasClickedSoundPlayer.make(session, figures_sounds, actions_reader)
    music_player = MusicPlayer.load()

    input_state = InputState.make(window)

    cell_selector = CellSelector.make(actions_reader, moves_maker, session.master)
    multiple_relocations_reader = MultipleRelocationsReader(session, cell_selector, input_state)
    moves_inputer = MovesInputer.make(actions_reader, multiple_relocations_reader, session, cell_selector)

    def prepare_pause_menu_opening() -> bool:
        need_to_open = cell_selector.get_coord() is MISSING
        cell_selector.unselect_cell()
        actions_reader.clear()
        return need_to_open

    pause_menu_open_requested = Event[None]()
    escape_press_handler = EscapePressHandler(prepare_pause_menu_opening, pause_menu_open_requested.invoke)

    mouse_movement_observer = MouseMovementObserver()

    yield language.get_ui_making_message()
    level_was_completed = Event[None]()
    human_players = [player for player in session.master.players
                     if not isinstance(player.inputer, BotPlayerInputer)]
    assert len(human_players) <= 1
    human_player = human_players[0] if human_players else MISSING

    def on_turn_had_started(player: Player) -> None:
        if player is not human_player:
            return

        cells = session.cells
        if len(cells.with_owner(player)) < sum(len(cells.with_owner(other))
                                               for other in session.master.players):
            return

        level_was_completed.invoke()
        if tutorial_index == read_finished_levels():
            increment_finished_levels()

    session.master.turn_had_started.subscribe(on_turn_had_started)

    def on_to_next_level_was_pressed() -> None:
        next_tutorial_index = tutorial_index + 1
        next_level_name = f"{TUTORIAL_MAP_PREFIX} {next_tutorial_index + 1}.json"
        scene.switch_to(LoadingScene.make(load_tutorial(window,
                                                        lambda: GameSessionLoader.make(next_level_name, ups).load(),
                                                        next_tutorial_index, ups)))

    end_turn_button_was_clicked = Event[None]()
    turn_start_preparations_had_finished = Event[None]()
    game_ui_layer_maker = GameUiLayerMaker(window,
                                           UiDrawer(),
                                           screen_shape,
                                           session,
                                           cell_selector,
                                           mouse_movement_observer,
                                           button_press_action_happened,
                                           moves_maker,
                                           turn_start_preparations_had_finished.subscriber,
                                           actions_reader)

    with Timer():
        ui_layer = game_ui_layer_maker.make_for_tutorial(tutorial_index, end_turn_button_was_clicked.invoke,
                                                         on_to_next_level_was_pressed, level_was_completed.subscriber)

    yield language.get_sprite_loading_message()
    hatching_map = HatchingMap()
    draw, figures_drawer, board_drawer, on_board_sprites_drawer = DrawMaker().make(screen_shape,
                                                                                   session.board,
                                                                                   in_game_time,
                                                                                   camera.orientation,
                                                                                   hatching_map,
                                                                                   cells_change_observer,
                                                                                   WaterAnimator.make,
                                                                                   window.draw_event_finished)

    cursor_layer = get_cursor_layer()
    camera_assistant = CameraAssistant.make(camera)
    layers = [
        cursor_layer,
        ui_layer,
        Layer(BoardDrawableLayer(session, draw, hovered_cell_getter, cell_selector, camera_assistant,
                                 multiple_relocations_reader, actions_reader), board_layer),
        Layer(WholeScreenDrawableLayer(draw), null_layer)
    ]

    players_moves_animations = MovesAnimator.make(on_board_sprites_drawer, figures_drawer, camera, session,
                                                  in_game_time)
    bots_moves_animations = MovesAnimator.make(on_board_sprites_drawer, figures_drawer, camera, session,
                                               in_game_time,
                                               speed_multiplier=(3 if Settings.open().need_to_play_bot_move_animations
                                                                 else float("inf")),
                                               volume_multiplier=.2)
    animators_switcher = MovesAnimatorsSwitcher.make(session.master, players_moves_animations, bots_moves_animations)

    annexation_map_updater = AnnexationMapUpdater.make(session, moves_maker, AnnexationMap(session))
    hatching_map_updater = AnnexationHatchingMapUpdater.make(session, hatching_map, board_drawer,
                                                             annexation_map_updater)

    turn_pass_animator = TurnPassAnimator(camera, to_target_camera_mover, in_game_time, session,
                                          hatching_map_updater, annexation_map_updater)

    game_rules_applier = (GameRulesApplier.with_default_rules(session,
                                                              annexation_map_updater,
                                                              board_drawer.not_updating_cells,
                                                              cell_changed_owner.invoke)
                          if tutorial_index + 1 in (6, 9, 10) else
                          GameRulesApplier.without_abandonments_and_privates(session,
                                                                             annexation_map_updater,
                                                                             board_drawer.not_updating_cells,
                                                                             cell_changed_owner.invoke))
    game_rules_applier.turn_start_preparations_had_finished.subscribe(turn_start_preparations_had_finished.invoke)

    updater = Updater.make(camera_mover, camera_orientation, screenshot_saver, escape_press_handler,
                           mouse_movement_observer, layers,
                           players_moves_maker(session, moves_maker, game_rules_applier,
                                               lambda move: animators_switcher.get().get_animation(move),
                                               turn_pass_animator.start_for_game,
                                               turn_pass_animator.end_for_game),
                           in_game_time,
                           [
                               annexation_map_updater.update,
                               hatching_map_updater.update,
                               music_player.update,
                           ])
    drawer = FrameDrawer.make(layers)

    continue_was_pressed = Event[None]()
    to_main_menu_was_pressed = Event[None]()

    pause_ui_layer = (PauseMenuUiLayerMaker(UiDrawer(), screen_shape, mouse_movement_observer)
                      .make_for_tutorial(window, continue_was_pressed.invoke, to_main_menu_was_pressed.invoke,
                                         pause_menu_open_requested.subscriber,
                                         lambda: scene.switch_to(LoadingScene.make(
                                             load_tutorial(
                                                 window,
                                                 GameSessionLoader.make(
                                                     f"{TUTORIAL_MAP_PREFIX} {tutorial_index + 1}.json",
                                                     ups).load,
                                                 tutorial_index, ups))
                                         ),
                                         combine(lambda: GameSessionSaver(session).save(TEMP_FILE),
                                                 lambda: scene.switch_to(LoadingScene.make(
                                                     load_tutorial(window, GameSessionLoader.make(TEMP_FILE, ups).load,
                                                                   tutorial_index, ups, is_reloading=True))))))

    pause_menu_layers = [
        cursor_layer,
        pause_ui_layer,
        Layer(WholeScreenDrawableLayer(Draw(BackgroundDrawer(screen_shape, PAUSE_MENU_BACKGROUND))), null_layer)
    ]

    game = GameScene(drawer, updater, InputState.make(window))
    pause_menu = PauseMenu.make(screenshot_saver, input_state, mouse_movement_observer, pause_menu_layers,
                                escape_press_handler)
    scene = GameWithPauseScene(game, pause_menu)

    user_inputer_builder = EventPlayerInputerBuilder()
    user_inputer_builder.set_move_was_read(moves_inputer.move_was_read)
    user_inputer_builder.set_need_to_end_turn(end_turn_button_was_clicked.subscriber)

    for player in session.master.players:
        if not isinstance(player.inputer, WantsToBeEventPlayerInputer):
            continue
        player.change_inputer(user_inputer_builder.build())

    pause_menu_open_requested.subscribe(scene.on_pause_menu_toggle_requested)
    continue_was_pressed.subscribe(scene.on_pause_menu_toggle_requested)
    to_main_menu_was_pressed.subscribe(window.reload)
    scene.was_switched.subscribe(lambda _: music_player.stop())

    if is_reloading:
        yield scene
        return

    for _ in game_rules_applier.on_turn_start():
        ...

    yield scene


@frozen
class Draw:
    _background_drawer: BackgroundDrawer

    def background(self) -> None:
        self._background_drawer.draw_background()
