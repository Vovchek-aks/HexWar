import math
from typing import Callable, Sequence

from attrs import frozen, Factory

from appearance.UI.box import BoxUi
from appearance.UI.button import ButtonUi, SwitchButtonUi, get_image_rectangle
from appearance.UI.image import ImageUi
from appearance.UI.layouts import VerticalLayoutUi, HorizontalLayoutUi
from appearance.UI.layouts.layout import LayoutUi
from appearance.UI.number_shortener import NumberShortener
from appearance.UI.stretcher import StretcherUi
from appearance.UI.text import TextUi, TextData, TextDataBuilder
from appearance.UI.text.test_size_synchroniser import TextSizeSynchroniser
from appearance.game_engine.game_engine_arc.window import Window
from appearance.graphics.colors import DEFAULT_BUTTON, ACTIVE_BUTTON, INVALID_BUTTON, RECTANGLE_BUTTON
from appearance.graphics.sprites import SpritesLoader, Sprite
from appearance.UI.drawer import UiDrawer
from appearance.input.clicks_catcher.click import Click, MouseButtons
from appearance.input.mouse_movement_observer import MouseMovementObserver
from appearance.input.moves_inputer.actions_reader import InputActionsReader
from appearance.input.moves_inputer.input_actions import ButtonPressAction, CreationButtonPressAction, \
    ConversionButtonPressAction, CaptureButtonPressAction, AttackButtonPressAction, PullingInitiationButtonPressAction, \
    PullingTerminationButtonPressAction, OreshnikLaunchButtonPressAction, CombinationButtonPressAction, \
    GradAttackButtonPressAction
from appearance.language import Language
from appearance.figure_action_tags import ARTILLERY_ATTACK, HOWITZER_ATTACK, GRAD_ATTACK, TANK_ATTACK, \
    ARTILLERY_INITIATE_PULLING, ARTILLERY_TERMINATE_PULLING, MOTORIZATION_TO_INFANTRY, CAPITAL_TO_TALL_CAPITAL, \
    CAPITAL_TO_WIDE_CAPITAL, TANK_AND_ARTILLERY_TO_HOWITZER, MOTORIZATION_AND_ARTILLERY_TO_GRAD, PURCHASE_SETTLEMENT, \
    PURCHASE_PRIVATE_LIGHT_FACTORY, PURCHASE_PRIVATE_HEAVY_FACTORY, MOBILISE_TOWN, INFANTRY_CAPTURE, \
    INFANTRY_TO_MOTORIZATION, LAUNCH_ORESHNIK, CONVERSIONS, COMBINATIONS, TAGS_OF, MOBILISE_SETTLEMENT, INFANTRY_SETTLE, \
    FLAG_OF_RESOURCE_TAKER, FIGURE_OF_TAG, MOVE_OF_TAG, ZERO_ASSAULT
from appearance.layer import Layer
from appearance.protocols import CellSelector, InputAction, ElementUi
from core.figures.figures_flags import ALL_TERRAINS, Terrain
from core.figures.resources_flow_flags import get_resource_flow
from core.moves.attack import Attack
from core.moves.capture import Capture
from core.moves.combination import Combination
from core.moves.conversion import Conversion
from core.moves.grad_attack import GradAttack
from core.moves.oreshnik_launch import OreshnikLaunch
from core.moves.relocations import Relocation, Assault
from core.player.inputers.bot_player_inputer import BotPlayerInputer
from core.protocols import GameSession, Player, MovesMaker, ValidMove, Creatable, Resource, Movable, ResourcesChanger, \
    ResourcesTaker, ResourcesAdder, CanLaunchOreshnik, CanPull, WithRestrictedTerrainKinds
from core.resources import Dollars, LightIndustryProducts, HeavyIndustryProducts, ResourcesGroup, get_resources_types
from mathematics.rectangle import Rectangle, RectangleBuilder
from mathematics.vector import Vector2, Vector2Int
import core.figures.figure as fig
from tags_counter import TagsCounter
from my_types import combine, NoArgsCache
from observer import Event, OnEventSubscriber
from statuses import MISSING, Status


@frozen
class GameUiLayerMaker:
    _window: Window
    _drawer: UiDrawer
    _screen_shape: Vector2Int
    _session: GameSession
    _cell_selector: CellSelector
    _mouse_movement_observer: MouseMovementObserver
    _button_press_action_happened: Event[ButtonPressAction, None]
    _moves_maker: MovesMaker
    _turn_start_preparations_had_finished: OnEventSubscriber[None]
    _actions_reader: InputActionsReader

    _language: Language = Factory(Language.from_meta)
    _sprites_loader: SpritesLoader = Factory(SpritesLoader.from_meta)

    _figure_menu_layer_activity_was_set_for: Event[bool, type[fig.Figure], None] = Factory(Event)

    def __attrs_post_init__(self) -> None:
        self._get_figure_menu_background.init(self)
        self._get_figure_menu_stickers.init(self)
        self._get_figure_hint_background.init(self)

    def make(self, on_end_turn_button_was_clicked: Callable[[], None]) -> Layer:
        resources, players_turn = self._make_resources_and_player_turn()

        end_turn_button = self._make_end_turn_button()
        end_turn_button.was_clicked.subscribe(on_end_turn_button_was_clicked)

        layers = [
            players_turn,
            self._make_player_top_list(),
            self._make_current_turn_ui(resources, end_turn_button),
            self._make_enemy_stats_indication(),
        ]

        return Layer.as_multiple(layers)

    def make_for_multibot(self) -> Layer:
        resources, players_turn = self._make_resources_and_player_turn()

        layers = [
            players_turn,
            resources,
            self._make_player_top_list(),
        ]

        return Layer.as_multiple(layers)

    def make_for_tutorial(self,
                          tutorial_index: int,
                          on_end_turn_button_was_clicked: Callable[[], None],
                          on_to_next_level_was_pressed: Callable[[], None],
                          level_was_completed: OnEventSubscriber[None]) -> Layer:
        first_levels_resources = (
            Dollars,
            LightIndustryProducts,
        )
        all_resources = (
            Dollars,
            LightIndustryProducts,
            HeavyIndustryProducts,
        )
        current_turn_ui_makers_and_resources = [
            (self._make_current_turn_ui_level_1, first_levels_resources),
            (self._make_current_turn_ui_level_2, first_levels_resources),
            (self._make_current_turn_ui_level_3, first_levels_resources),
            (self._make_current_turn_ui_level_4, first_levels_resources),
            (self._make_current_turn_ui_level_5, all_resources),
            (self._make_current_turn_ui_level_6, all_resources),
            (self._make_current_turn_ui_level_7, all_resources),
            (self._make_current_turn_ui_level_8, all_resources),
            (self._make_current_turn_ui, all_resources),
            (self._make_current_turn_ui, all_resources),
        ]
        make_current_turn_ui, allowed_resources = current_turn_ui_makers_and_resources[tutorial_index]

        return self._make_for_tutorial(tutorial_index, on_end_turn_button_was_clicked,
                                       allowed_resources, make_current_turn_ui,
                                       on_to_next_level_was_pressed
                                       if tutorial_index < len(current_turn_ui_makers_and_resources) - 1 else
                                       MISSING,
                                       level_was_completed)

    def _make_for_tutorial(self,
                           tutorial_index: int,
                           on_end_turn_button_was_clicked: Callable[[], None],
                           allowed_resources: Sequence[type[Resource]],
                           current_turn_ui_maker: Callable[[ElementUi, ButtonUi], Layer],
                           on_to_next_level_was_pressed: Callable[[], None] | Status,
                           level_was_completed: OnEventSubscriber[None]) -> Layer:
        resources, players_turn = self._make_resources_and_player_turn(allowed_resources)
        end_turn_button = self._make_end_turn_button()

        level_was_completed.subscribe(lambda: current_turn_ui.set_activity(False))
        level_was_completed.subscribe(lambda: hints.layer.set_activity(False))

        self._session.master.turn_had_started.subscribe(lambda player: current_turn_ui.set_activity(player.need_ui))
        you_won_screen = self._make_level_completion_screen(level_was_completed,
                                                            on_to_next_level_was_pressed)

        layers = [
            you_won_screen,
            players_turn,
            hints := self._make_tutorial_hints(tutorial_index),
            current_turn_ui := current_turn_ui_maker(resources, end_turn_button),
        ]

        if tutorial_index > 0:
            layers.append(self._make_enemy_stats_indication())

        end_turn_button.was_clicked.subscribe(combine(lambda: current_turn_ui.set_activity(False),
                                                      on_end_turn_button_was_clicked))

        return Layer.as_multiple(layers)

    def _make_current_turn_ui_level_1(self, _: ElementUi, end_turn_button: ButtonUi) -> Layer:
        return Layer.as_multiple([
            self._make_forest_menu_level_1(),
            self._make_infantry_menu_level_1(),
            self._make_capital_menu_level_1(),
            end_turn_button,
        ])

    def _make_current_turn_ui_level_2(self, _: ElementUi, end_turn_button: ButtonUi) -> Layer:
        return Layer.as_multiple([
            *self._make_terrain_kind_menus(),
            self._make_infantry_menu_level_2(),
            self._make_artillery_menu_level_2(),
            self._make_capital_menu_level_2(),
            self._make_bunker_menu(),
            end_turn_button,
        ])

    def _make_current_turn_ui_level_3(self, resources: ElementUi, end_turn_button: ButtonUi) -> Layer:
        table = [
            [fig.Infantry],
            [fig.Bunker],
            [fig.Artillery],
            [],
            [fig.TierOneCapital, fig.Town, fig.LightFactory]
        ]
        return Layer.as_multiple([
            *self._make_terrain_kind_menus(),
            self._make_figures_creation_menu(table),
            self._make_infantry_menu_level_3(),
            self._make_artillery_menu(),
            self._make_bunker_menu(),
            self._make_town_menu(),
            self._make_light_factory_menu(),
            self._make_capital_menu_level_3(),
            resources,
            end_turn_button,
        ])

    def _make_current_turn_ui_level_4(self, resources: ElementUi, end_turn_button: ButtonUi) -> Layer:
        table = [
            [fig.Infantry],
            [fig.Bunker],
            [fig.Artillery],
            [],
            [fig.TierOneCapital, fig.Town, fig.LightFactory]
        ]
        return Layer.as_multiple([
            *self._make_terrain_kind_menus(),
            self._make_figures_creation_menu(table),
            self._make_infantry_menu_level_4(),
            self._make_motorization_menu_level_4(),
            self._make_artillery_menu(),
            self._make_bunker_menu(),
            self._make_town_menu(),
            self._make_light_factory_menu(),
            self._make_capital_menu_level_3(),
            resources,
            end_turn_button,
        ])

    def _make_current_turn_ui_level_5(self, resources: ElementUi, end_turn_button: ButtonUi) -> Layer:
        table = [
            [fig.Infantry],
            [fig.Bunker],
            [fig.Artillery],
            [fig.Tank],
            [fig.TierOneCapital, fig.Town, fig.LightFactory, fig.HeavyFactory]
        ]

        return Layer.as_multiple([
            *self._make_terrain_kind_menus(),
            self._make_figures_creation_menu(table),
            self._make_infantry_menu_level_4(),
            self._make_motorization_menu_level_4(),
            self._make_tank_menu_level_5(),
            self._make_artillery_menu(),
            self._make_bunker_menu(),
            self._make_town_menu(),
            self._make_light_factory_menu(),
            self._make_heavy_factory_menu(),
            self._make_capital_menu_level_3(),
            resources,
            end_turn_button,
        ])

    def _make_current_turn_ui_level_6(self, resources: ElementUi, end_turn_button: ButtonUi) -> Layer:
        table = [
            [fig.Infantry],
            [fig.Bunker],
            [fig.Artillery],
            [fig.Tank],
            [fig.TierOneCapital, fig.Town, fig.LightFactory, fig.HeavyFactory]
        ]

        return Layer.as_multiple([
            *self._make_terrain_kind_menus(),
            self._make_figures_creation_menu(table),
            self._make_infantry_menu(),
            self._make_motorization_menu_level_4(),
            self._make_tank_menu_level_5(),
            self._make_artillery_menu(),
            self._make_bunker_menu(),
            self._make_town_menu(),
            self._make_light_factory_menu(),
            self._make_heavy_factory_menu(),
            self._make_capital_menu(),
            self._make_tall_capital_menu(),
            self._make_wide_capital_menu(),
            self._make_abandonment_menu(),
            self._make_settlement_menu(),
            self._make_private_light_factory_menu(),
            self._make_private_heavy_factory_menu(),
            resources,
            end_turn_button,
        ])

    def _make_current_turn_ui_level_7(self, resources: ElementUi, end_turn_button: ButtonUi) -> Layer:
        return Layer.as_multiple([
            *self._make_terrain_kind_menus(),
            self._make_infantry_menu(),
            self._make_motorization_menu(),
            self._make_grad_menu(),
            self._make_tank_menu_level_5(),
            self._make_artillery_menu(),
            self._make_bunker_menu(),
            self._make_town_menu(),
            self._make_light_factory_menu(),
            self._make_heavy_factory_menu(),
            self._make_capital_menu(),
            self._make_tall_capital_menu(),
            self._make_wide_capital_menu(),
            self._make_abandonment_menu(),
            self._make_settlement_menu(),
            self._make_private_light_factory_menu(),
            self._make_private_heavy_factory_menu(),
            resources,
            end_turn_button,
        ])

    def _make_current_turn_ui_level_8(self, resources: ElementUi, end_turn_button: ButtonUi) -> Layer:
        return Layer.as_multiple([
            *self._make_terrain_kind_menus(),
            self._make_infantry_menu(),
            self._make_motorization_menu(),
            self._make_grad_menu(),
            self._make_tank_menu(),
            self._make_howitzer_menu(),
            self._make_artillery_menu(),
            self._make_bunker_menu(),
            self._make_town_menu(),
            self._make_light_factory_menu(),
            self._make_heavy_factory_menu(),
            self._make_capital_menu(),
            self._make_tall_capital_menu(),
            self._make_wide_capital_menu(),
            self._make_abandonment_menu(),
            self._make_settlement_menu(),
            self._make_private_light_factory_menu(),
            self._make_private_heavy_factory_menu(),
            resources,
            end_turn_button,
        ])

    def _make_level_completion_screen(self,
                                      level_was_completed: OnEventSubscriber[None],
                                      on_to_next_level_was_pressed: Callable[[], None] | Status) -> Layer:
        need_button = on_to_next_level_was_pressed is not MISSING

        elements = [TextUi.make(self._drawer, self._get_you_won_text_rectangle(not need_button),
                                TextData.for_label(self._language.get_you_won_message()),
                                is_center=True)]

        if need_button:
            button = ButtonUi.make_null(self._language.get_to_next_level_message(), on_to_next_level_was_pressed,
                                        self._sprites_loader.load_button_5().colored_in(RECTANGLE_BUTTON),
                                        self._drawer, self._mouse_movement_observer)
            button.set_rectangle(self._get_to_next_level_button_rectangle())
            elements.append(button)

        layer = Layer.as_multiple(elements)
        layer.set_activity(False)
        level_was_completed.subscribe(lambda: layer.set_activity(True))
        return layer

    def _get_you_won_text_rectangle(self, need_to_center: bool) -> Rectangle:
        width = self._screen_shape.x * (.9 if need_to_center else .8)
        height = self._screen_shape.y * (1 if need_to_center else .3)

        top_margin = (self._screen_shape.y - height) * (.5 if need_to_center else .3)

        center_x = self._screen_shape.x / 2
        x = center_x - width / 2

        return (RectangleBuilder(self._screen_shape)
                .from_left_up()
                .set_shape(Vector2(width, height))
                .move(Vector2(x, top_margin))
                .adjust_for_shape()
                .build())

    def _get_to_next_level_button_rectangle(self) -> Rectangle:
        *_, free_space = self._get_you_won_text_rectangle(False).left_right_up_bottom

        width = self._screen_shape.x * .2
        height = self._screen_shape.y * .1

        bottom_margin = (free_space - height) * .5

        center_x = self._screen_shape.x / 2
        x = center_x - width / 2

        return (RectangleBuilder(self._screen_shape)
                .from_left_bottom()
                .set_shape(Vector2(width, height))
                .move(Vector2(x, bottom_margin))
                .adjust_for_shape()
                .build())

    def _make_player_top_list(self) -> LayoutUi:
        TOP_PLACES = 5
        MAX_NAME_LENGTH = 13

        layout = VerticalLayoutUi(RectangleBuilder(self._screen_shape)
                                  .from_right_up()
                                  .move(Vector2(20, 10))
                                  .set_shape(Vector2(self._screen_shape.x / 5,
                                                     self._screen_shape.y / 5))
                                  .adjust_for_shape()
                                  .build(),
                                  reserved=TOP_PLACES)

        def update() -> None:
            layout.clear()
            players = self._session.master.players
            rows = sorted(zip(players, map(self._session.cells.get_territories_and_production_ratios_of, players)),
                          key=lambda row: max(row[-1]), reverse=True)[:TOP_PLACES]
            first_element_synchroniser = TextSizeSynchroniser()
            first_row_synchroniser = TextSizeSynchroniser()
            synchroniser = TextSizeSynchroniser()
            add_row(first_element_synchroniser,
                    first_row_synchroniser,
                    self._language.get_player_top_message(),
                    self._language.get_territories_message(),
                    self._language.get_economy_message())
            for player, ratios in rows:
                add_row(synchroniser, synchroniser, get_player_name(player), *(f"{ratio:.0%}" for ratio in ratios))
            synchroniser.synchronise(first_element_synchroniser.size * .8)
            first_row_synchroniser.synchronise()

        def get_player_name(player: Player) -> str:
            name = player.data.name
            if len(name) <= MAX_NAME_LENGTH:
                return name
            return f"{name[:MAX_NAME_LENGTH - 3]}..."

        def add_row(first_synchroniser: TextSizeSynchroniser,
                    synchroniser: TextSizeSynchroniser,
                    first: str,
                    second: str,
                    third: str) -> None:
            row_ui = HorizontalLayoutUi(Rectangle.zero(), reserved=2)
            layout.append(row_ui)
            text = TextUi.make(self._drawer, Rectangle.zero(), TextData.debug(first), is_center=True)
            first_synchroniser.append(text)
            row_ui.append(text)
            ratios_ui = HorizontalLayoutUi(Rectangle.zero(), reserved=2, margin_ratio=0.01)
            row_ui.append(ratios_ui)
            ratios_texts = [TextUi.make(self._drawer, Rectangle.zero(), TextData.debug(line), is_center=True)
                            for line in (second, third)]
            synchroniser.extend(*ratios_texts)
            ratios_ui.extend(ratios_texts)

        self._session.master.turn_had_started.subscribe(lambda _: update())
        update()

        return layout

    def _make_resources_and_player_turn(self,
                                        resource_types: Sequence[type[Resource]] = (
                                                Dollars,
                                                LightIndustryProducts,
                                                HeavyIndustryProducts,
                                        )) -> tuple[VerticalLayoutUi, Layer]:
        width = self._screen_shape.x / 4
        height = self._screen_shape.y / 20
        current_player = TextUi.make(self._drawer,
                                     (RectangleBuilder(self._screen_shape)
                                      .from_left_up()
                                      .move(Vector2((self._screen_shape.x - width) / 2, 10))
                                      .set_shape(Vector2(width, height))
                                      .adjust_for_shape()
                                      .build()),
                                     TextData.debug('...'),
                                     is_center=True)
        current_turn = TextUi.make(self._drawer,
                                   (RectangleBuilder(self._screen_shape)
                                    .from_left_up()
                                    .move(Vector2((self._screen_shape.x - width) / 2, height + 20))
                                    .set_shape(Vector2(width, height))
                                    .adjust_for_shape()
                                    .build()),
                                   TextData.debug('...'),
                                   is_center=True)

        resources, update_resources = self._make_resources(resource_types)

        def on_turn_passed(player: Player) -> None:
            name = player.data.name
            current_player.set_text(name)
            current_turn.set_text(f"{self._session.master.current_turn}")
            update_resources()

        self._turn_start_preparations_had_finished.subscribe(
            lambda: on_turn_passed(self._session.master.current_player)
        )
        self._moves_maker.current_player_resources_flow_could_have_changed.subscribe(update_resources)
        for player in self._session.master.players:
            player.resources.has_changed.subscribe(lambda *_: update_resources())

        on_turn_passed(self._session.master.current_player)
        return resources, Layer.as_multiple([current_player, current_turn])

    def _make_resources(self, resources: Sequence[type[Resource]]) -> tuple[VerticalLayoutUi, Callable[[], None]]:
        height_multiplier = len(resources) / 3

        layout = VerticalLayoutUi((RectangleBuilder(self._screen_shape)
                                   .from_left_up()
                                   .move(Vector2(20, 10))
                                   .set_shape(Vector2(self._screen_shape.x / 6,
                                                      self._screen_shape.y / 5 * height_multiplier))
                                   .adjust_for_shape()
                                   .build()),
                                  margin_ratio=.05,
                                  reserved=len(resources))
        text_of = dict[type[Resource], TextUi]()
        for resource in resources:
            text_of[resource] = self._append_square_image_and_text_to(layout,
                                                                      self._sprites_loader
                                                                      .load_resource_sprite(resource),
                                                                      TextData.debug)

        synchroniser = TextSizeSynchroniser()
        synchroniser.extend(*text_of.values())

        def update() -> None:
            player = self._session.master.current_player

            for resource_type in resources:
                amount = player.resources.get(resource_type).amount
                line = f":  {NumberShortener.shorten(amount)}"
                if isinstance(player.inputer, BotPlayerInputer):
                    text_of[resource_type].set_text(line)
                    continue

                flow = get_resource_flow(player, resource_type, self._session)
                sign = '+' if flow >= 0 else ''
                text_of[resource_type].set_text(f"{line} ({sign}{NumberShortener.shorten(flow)})")
            synchroniser.synchronise()

        return layout, update

    def _append_square_image_and_text_to(self,
                                         layout: LayoutUi,
                                         sprite: Sprite,
                                         get_text_data: Callable[[], TextData]) -> TextUi:
        horizontal = HorizontalLayoutUi(Rectangle.ones(), reserved=2, margin_ratio=0.01)
        layout.append(horizontal)
        height = horizontal.rectangle.shape.y
        non_empty_width = horizontal.rectangle.shape.x * (1 - horizontal.margin_ratio)
        ratio = height / non_empty_width
        weight = ratio / (1 - ratio)
        horizontal.append(ImageUi.make(self._drawer, Rectangle.ones(), sprite), weight=weight)
        text = TextUi.make_with_anchors(self._drawer, Rectangle.zero(), get_text_data(), anchor_x=TextUi.LEFT)
        horizontal.append(text)
        return text

    def _make_current_turn_ui(self, resources: VerticalLayoutUi, end_turn_button: ButtonUi) -> Layer:
        table = [
            [fig.Infantry],
            [fig.Bunker],
            [fig.Artillery],
            [fig.Tank, fig.MissileSilo],
            [fig.TierOneCapital, fig.Town, fig.LightFactory, fig.HeavyFactory]
        ]

        layer = Layer.as_multiple([
            *self._make_terrain_kind_menus(),
            self._make_figures_creation_menu(table),
            self._make_infantry_menu(),
            self._make_motorization_menu(),
            self._make_tank_menu(),
            self._make_artillery_menu(),
            self._make_howitzer_menu(),
            self._make_grad_menu(),
            self._make_town_menu(),
            self._make_light_factory_menu(),
            self._make_heavy_factory_menu(),
            self._make_settlement_menu(),
            self._make_private_light_factory_menu(),
            self._make_private_heavy_factory_menu(),
            self._make_capital_menu(),
            self._make_tall_capital_menu(),
            self._make_wide_capital_menu(),
            self._make_bunker_menu(),
            self._make_abandonment_menu(),
            self._make_missile_silo_menu(),
            resources,
            end_turn_button,
        ])
        layer.set_activity(self._session.master.current_player.need_ui)
        self._session.master.turn_had_started.subscribe(lambda player: layer.set_activity(player.need_ui))
        return layer

    def _make_end_turn_button(self) -> ButtonUi:
        button_background = self._sprites_loader.load_button_3().colored_in(RECTANGLE_BUTTON)
        button_text = TextData.for_button(self._language.get_end_turn_message())
        button = ButtonUi.make(self._drawer,
                               get_image_rectangle(RectangleBuilder(self._screen_shape)
                                                   .from_right_bottom()
                                                   .move(Vector2(30, 30))
                                                   .set_shape(Vector2(130, 20))
                                                   .adjust_for_shape()
                                                   .build()),
                               button_background,
                               self._mouse_movement_observer,
                               button_text)

        return button

    def _make_figures_creation_menu(self, table: list[list[type(fig.Figure)]]) -> Layer:
        shape = Vector2Int(4, 5)
        assert len(table) <= shape.y
        assert len(table[0]) <= shape.x

        height = self._screen_shape.y * 0.37
        rectangle = (RectangleBuilder(self._screen_shape)
                     .from_left_bottom()
                     .move(Vector2(20, 20))
                     .set_shape(Vector2(height * shape.x / shape.y, height))
                     .adjust_for_shape()
                     .build())

        hint_margin_ratio = 0.03
        layout = HorizontalLayoutUi(RectangleBuilder(self._screen_shape)
                                    .from_left_bottom()
                                    .move(rectangle.position)
                                    .set_shape(Vector2(rectangle.shape.x * 2 / (1 - hint_margin_ratio),
                                                       rectangle.shape.y))
                                    .adjust_for_shape()
                                    .build(),
                                    margin_ratio=hint_margin_ratio,
                                    reserved=2)

        buttons = StretcherUi(Rectangle.zero())
        hint_box = BoxUi(Rectangle(Vector2.zero(), rectangle.shape))
        layout.append(buttons)
        layout.append(hint_box)

        buttons_availability_setters = list[Callable[[], None]]()
        buttons.append(self._make_figures_creation_buttons(hint_box, shape, table, buttons.rectangle,
                                                           buttons_availability_setters))
        buttons.append(ImageUi.make(self._drawer, buttons.rectangle, self._sprites_loader.load_background_2_to_3()))

        def set_buttons_availability() -> None:
            if not layout.layer.is_active:
                return

            for setter in buttons_availability_setters:
                setter()

        layout.layer.set_activity(True)
        self._cell_selector.cell_was_selected.subscribe(lambda _: layout.layer.set_activity(False))
        self._cell_selector.cell_was_unselected.subscribe(lambda: layout.layer.set_activity(True))
        self._cell_selector.cell_was_unselected.subscribe(set_buttons_availability)
        self._moves_maker.move_was_made.subscribe(lambda *_: set_buttons_availability())
        self._turn_start_preparations_had_finished.subscribe(set_buttons_availability)
        set_buttons_availability()

        return layout.layer

    def _make_figures_creation_buttons(self,
                                       hint_box: BoxUi,
                                       shape: Vector2Int,
                                       table: list[list[type(fig.Figure)]],
                                       outer_rectangle: Rectangle,
                                       buttons_availability_setters: list[Callable[[], None]]) -> LayoutUi:
        margin = outer_rectangle.shape.y * .06
        rectangle = Rectangle(outer_rectangle.position + Vector2.ones() * margin,
                              outer_rectangle.shape - Vector2.ones() * margin * 2)

        rectangle_ratio = rectangle.shape.x / rectangle.shape.y
        target_ratio = shape.x / shape.y
        assert abs(rectangle_ratio - target_ratio) < 0.1, f"{rectangle_ratio:.2f} {target_ratio:.2f}"

        height_margin_ratio = 0.05
        button_size = rectangle.shape.y * (1 - height_margin_ratio) / shape.y
        width_margin_ratio = 1 - button_size * shape.x / rectangle.shape.x

        background = ImageUi.make(self._drawer, hint_box.rectangle, self._sprites_loader.load_background_2_to_3())
        counter = TagsCounter()

        layout = VerticalLayoutUi(rectangle, height_margin_ratio, reserved=shape.y)
        for row in table:
            self._add_row_of_creation_buttons_with(layout, background, counter, hint_box, shape.x, width_margin_ratio,
                                                   buttons_availability_setters, *row)

        hint_box.append(background)
        background.layer.set_activity(False)
        counter.tags_count_had_changed.subscribe(background.layer.set_activity)

        return layout

    def _add_row_of_creation_buttons_with(self,
                                          layout: VerticalLayoutUi,
                                          background: ImageUi,
                                          counter: TagsCounter,
                                          hint_box: BoxUi,
                                          width: int,
                                          margin_ratio: float,
                                          buttons_availability_setters: list[Callable[[], None]],
                                          *figures: type[fig.Figure]) -> None:
        horizontal_layout = HorizontalLayoutUi(Rectangle.zero(), margin_ratio, reserved=width)
        layout.append(horizontal_layout)
        for figure in figures:
            horizontal_layout.append(self._make_figure_creation_button(figure, background, counter, hint_box,
                                                                       buttons_availability_setters))

    def _make_figure_creation_button(self,
                                     figure: type[fig.Figure],
                                     background: ImageUi,
                                     counter: TagsCounter,
                                     hint_box: BoxUi,
                                     buttons_availability_setters: list[Callable[[], None]]) -> ButtonUi:
        white_background = self._sprites_loader.load_figure_creation_button_for(figure)
        background_color = white_background.colored_in(DEFAULT_BUTTON)
        background_active = white_background.colored_in(ACTIVE_BUTTON)
        background_invalid = white_background.colored_in(INVALID_BUTTON)

        button = ButtonUi.make(self._drawer, Rectangle.ones(), background_color,
                               self._mouse_movement_observer)

        hint_synchroniser = TextSizeSynchroniser()
        hint_box.append(self._make_figure_creation_button_hint(background, counter, hint_synchroniser, figure, button))
        hint_synchroniser.synchronise()

        def is_available() -> bool:
            return self._session.master.current_player.resources.can_take(figure.FLAGS.get(Creatable).cost)

        def set_availability() -> None:
            if not is_available():
                button.image.set_sprite(background_invalid)
                return

            button.image.set_sprite(background_color
                                    if button.image.sprite.get() is background_invalid.get() else
                                    button.image.sprite)

        buttons_availability_setters.append(set_availability)

        # DO NOT TOUCH ANYTHING BELOW
        event_to_subscribe_on = self._window.update_finished
        self._cell_selector.cell_was_selected.subscribe(lambda *_:
                                                        event_to_subscribe_on.unsubscribe(on_event_had_happened,
                                                                                          is_strict=False))

        def on_button_was_set_not_active(_: InputAction, is_last: bool) -> None:
            set_availability()
            event_to_subscribe_on.unsubscribe(on_event_had_happened, is_strict=False)

            if not is_last:
                return

            if self._cell_selector.get_coord() is not MISSING:
                return

            event_to_subscribe_on.subscribe(on_event_had_happened)

        make_active = self._make_button_activatable(button, background_active,
                                                    lambda: CreationButtonPressAction(self._cell_selector.get_coord(),
                                                                                      figure),
                                                    lambda action: isinstance(action, CreationButtonPressAction) and
                                                                   action.figure == figure,
                                                    is_available,
                                                    on_button_was_set_not_active)

        def on_event_had_happened(*_: ...) -> None:
            event_to_subscribe_on.unsubscribe(on_event_had_happened)
            make_active()

        return button

    def _make_figure_creation_button_hint(self,
                                          background: ImageUi,
                                          counter: TagsCounter,
                                          synchroniser: TextSizeSynchroniser,
                                          figure: type[fig.Figure],
                                          button: ButtonUi) -> StretcherUi:
        title = self._language.get_figure_name(figure)
        content = [
            *self._language.get_creation_hint(figure),
            "",
        ]

        content_ui = [TextUi.make(self._drawer,
                                  Rectangle.ones(),
                                  self._get_text_data_builder_for_hint(line)
                                  .build())
                      for line in content]
        synchroniser.extend(*content_ui)

        self._append_resources(synchroniser, content_ui, figure.FLAGS.get(Creatable).cost)
        hint = self._make_button_hint(title, content_ui, button, background.rectangle, lambda: True, counter)

        return hint

    def _make_mountain_menu(self) -> Layer:
        return self._make_figure_menu(fig.Mountain, [], [])

    def _make_forest_menu(self) -> Layer:
        return self._make_figure_menu(fig.Forest, [], [])

    def _make_forest_menu_level_1(self) -> Layer:
        return self._make_figure_menu(fig.Forest, [], [], need_strength_and_hardness=False)

    def _make_swamp_menu(self) -> Layer:
        return self._make_figure_menu(fig.Swamp, [], [])

    def _make_desert_menu(self) -> Layer:
        return self._make_figure_menu(fig.Desert, [], [])

    def _make_terrain_kind_menus(self) -> list[Layer]:
        return [
            self._make_mountain_menu(),
            self._make_forest_menu(),
            self._make_swamp_menu(),
            self._make_desert_menu(),
        ]

    def _make_infantry_menu(self) -> Layer:
        to_motorize, _ = self._make_figure_action_button(INFANTRY_TO_MOTORIZATION)
        to_motorize.was_clicked.subscribe(lambda: self._button_press_action_happened
                                          .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                              fig.Motorization)))

        capture = self._make_activatable_figure_action_button(INFANTRY_CAPTURE,
                                                              lambda: CaptureButtonPressAction(
                                                                  self._cell_selector.get_coord()
                                                              ))

        settle, _ = self._make_figure_action_button(INFANTRY_SETTLE)
        settle.was_clicked.subscribe(lambda: self._button_press_action_happened
                                     .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                         fig.Settlement)))

        return self._make_figure_menu(fig.Infantry, [to_motorize, capture, settle],
                                      [INFANTRY_TO_MOTORIZATION, INFANTRY_CAPTURE, INFANTRY_SETTLE])

    def _make_infantry_menu_level_1(self) -> Layer:
        return self._make_figure_menu(fig.Infantry, [], [], need_resources=False, need_strength_and_hardness=False)

    def _make_infantry_menu_level_2(self) -> Layer:
        capture = self._make_activatable_figure_action_button(INFANTRY_CAPTURE,
                                                              lambda: CaptureButtonPressAction(
                                                                  self._cell_selector.get_coord()
                                                              ))

        return self._make_figure_menu(fig.Infantry, [capture], [INFANTRY_CAPTURE], need_resources=False)

    def _make_infantry_menu_level_3(self) -> Layer:
        capture = self._make_activatable_figure_action_button(INFANTRY_CAPTURE,
                                                              lambda: CaptureButtonPressAction(
                                                                  self._cell_selector.get_coord()
                                                              ))

        return self._make_figure_menu(fig.Infantry, [capture], [INFANTRY_CAPTURE])

    def _make_infantry_menu_level_4(self) -> Layer:
        to_motorize, _ = self._make_figure_action_button(INFANTRY_TO_MOTORIZATION)
        to_motorize.was_clicked.subscribe(lambda: self._button_press_action_happened
                                          .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                              fig.Motorization)))

        capture = self._make_activatable_figure_action_button(INFANTRY_CAPTURE,
                                                              lambda: CaptureButtonPressAction(
                                                                  self._cell_selector.get_coord()
                                                              ))

        return self._make_figure_menu(fig.Infantry, [to_motorize, capture],
                                      [INFANTRY_TO_MOTORIZATION, INFANTRY_CAPTURE])

    def _make_motorization_menu(self) -> Layer:
        to_infantry, _ = self._make_figure_action_button(MOTORIZATION_TO_INFANTRY)
        to_infantry.was_clicked.subscribe(lambda: self._button_press_action_happened
                                          .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                              fig.Infantry)))
        combine = self._make_activatable_figure_action_button(MOTORIZATION_AND_ARTILLERY_TO_GRAD,
                                                              lambda: CombinationButtonPressAction(
                                                                  self._cell_selector.get_coord(), fig.Grad
                                                              ))

        return self._make_figure_menu(fig.Motorization,
                                      [to_infantry, combine],
                                      [MOTORIZATION_TO_INFANTRY, MOTORIZATION_AND_ARTILLERY_TO_GRAD])

    def _make_motorization_menu_level_4(self) -> Layer:
        to_infantry, _ = self._make_figure_action_button(MOTORIZATION_TO_INFANTRY)
        to_infantry.was_clicked.subscribe(lambda: self._button_press_action_happened
                                          .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                              fig.Infantry)))

        return self._make_figure_menu(fig.Motorization,
                                      [to_infantry], [MOTORIZATION_TO_INFANTRY])

    def _make_town_menu(self) -> Layer:
        mobilise, _ = self._make_figure_action_button(MOBILISE_TOWN)
        mobilise.was_clicked.subscribe(lambda: self._button_press_action_happened
                                       .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                           fig.Infantry)))
        return self._make_figure_menu(fig.Town, [mobilise], [MOBILISE_TOWN])

    def _make_light_factory_menu(self) -> Layer:
        return self._make_figure_menu(fig.LightFactory, [], [])

    def _make_heavy_factory_menu(self) -> Layer:
        return self._make_figure_menu(fig.HeavyFactory, [], [])

    def _make_settlement_menu(self) -> Layer:
        purchase, _ = self._make_figure_action_button(PURCHASE_SETTLEMENT)
        purchase.was_clicked.subscribe(lambda: self._button_press_action_happened
                                       .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                           fig.Town)))

        mobilise, _ = self._make_figure_action_button(MOBILISE_SETTLEMENT)
        mobilise.was_clicked.subscribe(lambda: self._button_press_action_happened
                                       .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                           fig.Infantry)))

        return self._make_figure_menu(fig.Settlement, [purchase, mobilise], [PURCHASE_SETTLEMENT, MOBILISE_SETTLEMENT])

    def _make_private_light_factory_menu(self) -> Layer:
        purchase, _ = self._make_figure_action_button(PURCHASE_PRIVATE_LIGHT_FACTORY)
        purchase.was_clicked.subscribe(lambda: self._button_press_action_happened
                                       .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                           fig.LightFactory)))
        return self._make_figure_menu(fig.PrivateLightFactory, [purchase], [PURCHASE_PRIVATE_LIGHT_FACTORY])

    def _make_private_heavy_factory_menu(self) -> Layer:
        purchase, _ = self._make_figure_action_button(PURCHASE_PRIVATE_HEAVY_FACTORY)
        purchase.was_clicked.subscribe(lambda: self._button_press_action_happened
                                       .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                           fig.HeavyFactory)))
        return self._make_figure_menu(fig.PrivateHeavyFactory, [purchase], [PURCHASE_PRIVATE_HEAVY_FACTORY])

    def _make_capital_menu(self) -> Layer:
        to_tall_capital, _ = self._make_figure_action_button(CAPITAL_TO_TALL_CAPITAL)
        to_tall_capital.was_clicked.subscribe(lambda: self._button_press_action_happened
                                              .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                                  fig.TallCapital)))

        to_wide_capital, _ = self._make_figure_action_button(CAPITAL_TO_WIDE_CAPITAL)
        to_wide_capital.was_clicked.subscribe(lambda: self._button_press_action_happened
                                              .invoke(ConversionButtonPressAction(self._cell_selector.get_coord(),
                                                                                  fig.WideCapital)))
        return self._make_figure_menu(fig.TierOneCapital, [to_tall_capital, to_wide_capital],
                                      [CAPITAL_TO_TALL_CAPITAL, CAPITAL_TO_WIDE_CAPITAL])

    def _make_capital_menu_level_1(self) -> Layer:
        return self._make_figure_menu(fig.TierOneCapital, [], [],
                                      need_resources=False, need_strength_and_hardness=False)

    def _make_capital_menu_level_2(self) -> Layer:
        return self._make_figure_menu(fig.TierOneCapital, [], [], need_resources=False)

    def _make_capital_menu_level_3(self) -> Layer:
        return self._make_figure_menu(fig.TierOneCapital, [], [])

    def _make_tall_capital_menu(self) -> Layer:
        return self._make_figure_menu(fig.TallCapital, [], [])

    def _make_wide_capital_menu(self) -> Layer:
        return self._make_figure_menu(fig.WideCapital, [], [])

    def _make_bunker_menu(self) -> Layer:
        return self._make_figure_menu(fig.Bunker, [], [])

    def _make_abandonment_menu(self) -> Layer:
        return self._make_figure_menu(fig.Abandonment, [], [])

    def _make_missile_silo_menu(self) -> Layer:
        launch_oreshnik = self._make_activatable_figure_action_button(LAUNCH_ORESHNIK,
                                                                      lambda: OreshnikLaunchButtonPressAction(
                                                                          self._cell_selector.get_coord()
                                                                      ))

        return self._make_figure_menu(fig.MissileSilo, [launch_oreshnik], [LAUNCH_ORESHNIK])

    def _make_tank_menu(self) -> Layer:
        attack = self._make_activatable_figure_action_button(TANK_ATTACK,
                                                             lambda: AttackButtonPressAction(
                                                                 self._cell_selector.get_coord()
                                                             ))
        combine = self._make_activatable_figure_action_button(TANK_AND_ARTILLERY_TO_HOWITZER,
                                                              lambda: CombinationButtonPressAction(
                                                                  self._cell_selector.get_coord(), fig.Howitzer
                                                              ))

        return self._make_figure_menu(fig.Tank, [attack, combine], [TANK_ATTACK, TANK_AND_ARTILLERY_TO_HOWITZER])

    def _make_tank_menu_level_5(self) -> Layer:
        attack = self._make_activatable_figure_action_button(TANK_ATTACK,
                                                             lambda: AttackButtonPressAction(
                                                                 self._cell_selector.get_coord()
                                                             ))

        return self._make_figure_menu(fig.Tank, [attack], [TANK_ATTACK])

    def _make_artillery_menu(self) -> Layer:
        attack = self._make_activatable_figure_action_button(ARTILLERY_ATTACK,
                                                             lambda: AttackButtonPressAction(
                                                                 self._cell_selector.get_coord()
                                                             ))

        attach = self._make_activatable_figure_action_button(ARTILLERY_INITIATE_PULLING,
                                                             lambda: PullingInitiationButtonPressAction(
                                                                 self._cell_selector.get_coord()
                                                             ))

        detach, _ = self._make_figure_action_button(ARTILLERY_TERMINATE_PULLING)
        detach.was_clicked.subscribe(lambda: self._button_press_action_happened
                                     .invoke(PullingTerminationButtonPressAction(self._cell_selector.get_coord())))

        attach_detach = SwitchButtonUi.make(Rectangle(Vector2.zero(), Vector2.ones()), attach, detach)

        def switch_if_needed() -> None:
            coord = self._cell_selector.get_coord()
            if coord is MISSING:
                return

            cell = self._session.board[coord]
            if not isinstance(figure := cell.figure, fig.Artillery):
                return

            is_pullable = self._session.pulling_connections.is_pullable(figure)
            is_attach_button_active = attach.layer.is_active

            if is_pullable == is_attach_button_active:
                attach_detach.next()

        self._cell_selector.cell_was_selected.subscribe(lambda _: switch_if_needed())
        self._moves_maker.board_move_was_made.subscribe(lambda _: switch_if_needed())

        return self._make_figure_menu(fig.Artillery,
                                      [attack, attach_detach],
                                      [ARTILLERY_ATTACK, (ARTILLERY_INITIATE_PULLING, ARTILLERY_TERMINATE_PULLING)])

    def _make_artillery_menu_level_2(self) -> Layer:
        attack = self._make_activatable_figure_action_button(ARTILLERY_ATTACK,
                                                             lambda: AttackButtonPressAction(
                                                                 self._cell_selector.get_coord()
                                                             ))

        attach = self._make_activatable_figure_action_button(ARTILLERY_INITIATE_PULLING,
                                                             lambda: PullingInitiationButtonPressAction(
                                                                 self._cell_selector.get_coord()
                                                             ))

        detach, _ = self._make_figure_action_button(ARTILLERY_TERMINATE_PULLING)
        detach.was_clicked.subscribe(lambda: self._button_press_action_happened
                                     .invoke(PullingTerminationButtonPressAction(self._cell_selector.get_coord())))

        attach_detach = SwitchButtonUi.make(Rectangle(Vector2.zero(), Vector2.ones()), attach, detach)

        def switch_if_needed() -> None:
            coord = self._cell_selector.get_coord()
            if coord is MISSING:
                return

            cell = self._session.board[coord]
            if not isinstance(figure := cell.figure, fig.Artillery):
                return

            is_pullable = self._session.pulling_connections.is_pullable(figure)
            is_attach_button_active = attach.layer.is_active

            if is_pullable == is_attach_button_active:
                attach_detach.next()

        self._cell_selector.cell_was_selected.subscribe(lambda _: switch_if_needed())
        self._moves_maker.board_move_was_made.subscribe(lambda _: switch_if_needed())

        return self._make_figure_menu(fig.Artillery,
                                      [attack, attach_detach],
                                      [ARTILLERY_ATTACK, (ARTILLERY_INITIATE_PULLING, ARTILLERY_TERMINATE_PULLING)],
                                      need_resources=False)

    def _make_howitzer_menu(self) -> Layer:
        attack = self._make_activatable_figure_action_button(HOWITZER_ATTACK,
                                                             lambda: AttackButtonPressAction(
                                                                 self._cell_selector.get_coord()
                                                             ))

        return self._make_figure_menu(fig.Howitzer, [attack], [HOWITZER_ATTACK])

    def _make_grad_menu(self) -> Layer:
        attack = self._make_activatable_figure_action_button(GRAD_ATTACK,
                                                             lambda: GradAttackButtonPressAction(
                                                                 self._cell_selector.get_coord()
                                                             ))

        return self._make_figure_menu(fig.Grad, [attack], [GRAD_ATTACK])

    def _make_figure_menu(self,
                          figure: type[fig.Figure],
                          buttons: list[ButtonUi | SwitchButtonUi],
                          button_tags: list[str | tuple[str, ...]],
                          *,
                          need_resources: bool = True,
                          need_strength_and_hardness: bool = True) -> Layer:
        assert len(buttons) == len(button_tags)

        menu_background = self._get_figure_menu_background()
        stickers = self._get_figure_menu_stickers()
        menu_content = self._make_figure_menu_without_hints(figure, buttons, need_resources, need_strength_and_hardness)

        hint_background: ImageUi = self._get_figure_hint_background()
        hint_box = BoxUi(hint_background.rectangle)

        counter = TagsCounter()

        layer = Layer.as_multiple([
            menu_content,
            menu_background,
            stickers,
            hint_box,
            hint_background
        ])

        for button, tag in zip(buttons, button_tags):
            if not isinstance(button, SwitchButtonUi):
                synchroniser = TextSizeSynchroniser()
                hint_box.append(self._make_figure_menu_button_hint(synchroniser, button, tag,
                                                                   hint_background.rectangle,
                                                                   layer, counter))
                synchroniser.synchronise()
                continue
            for button_, tag_ in zip(button.buttons, tag):
                synchroniser = TextSizeSynchroniser()
                hint_box.append(self._make_figure_menu_button_hint(synchroniser, button_, tag_,
                                                                   hint_background.rectangle,
                                                                   layer, counter))
                synchroniser.synchronise()

        counter.tags_count_had_changed.subscribe(hint_background.layer.set_activity)
        hint_background.layer.set_activity(False)

        self._bind_layer_to_cell_with_figure_selection(layer, figure)
        return layer

    @NoArgsCache
    def _get_figure_menu_background(self) -> ImageUi:
        scale = self._screen_shape.y / 720

        background_margin = Vector2(20, 20) * scale
        background_shape = Vector2(338, 225) * scale
        background = ImageUi.make(self._drawer,
                                  RectangleBuilder(self._screen_shape)
                                  .from_left_bottom()
                                  .move(background_margin)
                                  .set_shape(background_shape)
                                  .adjust_for_shape()
                                  .build(),
                                  self._sprites_loader.load_background_3_to_2())

        return background

    @NoArgsCache
    def _get_figure_hint_background(self) -> ImageUi:
        return self._make_figure_hint_background()

    def _make_figure_hint_background(self) -> ImageUi:
        menu_background = self._get_figure_menu_background()
        menu_width, menu_height = menu_background.rectangle.shape
        background = ImageUi.make(self._drawer,
                                  Rectangle(menu_background.rectangle.position + Vector2.right(10 + menu_width),
                                            Vector2(menu_height, menu_height)),
                                  self._sprites_loader.load_background_2_to_3())

        return background

    @NoArgsCache
    def _get_figure_menu_stickers(self) -> Layer:
        background: Rectangle = self._get_figure_menu_background().rectangle

        terrains: list[Terrain] = [
            fig.TerrainMountain,
            fig.TerrainForest,
            fig.TerrainDesert,
            fig.TerrainSwamp,
        ]
        assert len(ALL_TERRAINS) == len(terrains)

        sticker_shape = Vector2(65, 154)
        sticker_shape *= .1 * background.shape.x / sticker_shape.x

        margin = HorizontalLayoutUi.DEFAULT_MARGIN_RATIO
        layout = HorizontalLayoutUi(RectangleBuilder(self._screen_shape)
                                    .from_left_bottom()
                                    .set_shape(Vector2(sticker_shape.x * len(terrains) * (1 + margin),
                                                       sticker_shape.y))
                                    .move(background.position +
                                          Vector2(background.shape.x / 20,
                                                  background.shape.y - sticker_shape.y / 2))
                                    .build(),
                                    reserved=len(terrains))

        sticker_of_terrain = dict[Terrain, ImageUi]()
        for terrain in terrains:
            image = ImageUi.make(self._drawer, Rectangle.ones(),
                                 self._sprites_loader.load_terrain_sticker_for(terrain))
            sticker_of_terrain[terrain] = image
            layout.append(image)

        last_terrain_sticker = sticker_of_terrain[terrains[-1]].rectangle

        assault_sticker = ImageUi.make(self._drawer, Rectangle(last_terrain_sticker.position
                                                               + Vector2.right(sticker_shape.x * 1.5),
                                                               last_terrain_sticker.shape),
                                       self._sprites_loader.load_sticker_assault())

        layer = Layer.as_multiple([
            layout,
            assault_sticker
        ])

        def on_layer_activity_was_set_for(is_active: bool, figure: type[fig.Figure]) -> None:
            coord = self._cell_selector.get_coord()
            if coord is MISSING:
                layer.set_activity(False)
                return

            if not isinstance(self._session.board[coord].figure, figure):
                return

            if not is_active:
                return

            layer.set_activity(True)

            assault_sticker.layer.set_activity(Movable in figure.FLAGS
                                               and figure.get_cost_of(ZERO_ASSAULT) <= figure.MOVES_BUDGET)

            if not (with_restricted_terrain_kinds := figure.FLAGS.get(WithRestrictedTerrainKinds)):
                for sticker in sticker_of_terrain.values():
                    sticker.layer.set_activity(False)
                return

            for terrain, sticker in sticker_of_terrain.items():
                sticker.layer.set_activity(terrain not in with_restricted_terrain_kinds.terrain_kinds)

        self._figure_menu_layer_activity_was_set_for.subscribe(on_layer_activity_was_set_for)

        return layer

    def _make_figure_menu_without_hints(self,
                                        figure_type: type[fig.Figure],
                                        buttons: list[ButtonUi | SwitchButtonUi],
                                        need_resources: bool = True,
                                        need_strength_and_hardness: bool = True) -> StretcherUi:
        BUTTONS_COUNT = 5
        assert len(buttons) <= BUTTONS_COUNT

        scale = self._screen_shape.y / 720
        background: Rectangle = self._get_figure_menu_background().rectangle

        title_height = background.shape.y / 6
        title_margin = Vector2(20 * scale, background.shape.y - 15 * scale - title_height)
        title = TextUi.make(self._drawer,
                            RectangleBuilder(self._screen_shape)
                            .move(background.position + title_margin)
                            .set_shape(Vector2(background.shape.x - title_margin.x * 2,
                                               title_height))
                            .build(),
                            TextDataBuilder()
                            .set_text(self._language.get_figure_name(figure_type))
                            .hints_font()
                            .black_colored()
                            .build())

        layout_margin = Vector2(20, 20) * scale
        buttons_position = background.position + layout_margin
        buttons_width = background.shape.x - layout_margin.x * 2 - 5
        buttons_height = background.shape.y / 4

        margin_ratio = 1 - BUTTONS_COUNT / (buttons_width / buttons_height)
        buttons_layout = HorizontalLayoutUi(RectangleBuilder(self._screen_shape)
                                            .from_left_bottom()
                                            .move(buttons_position)
                                            .set_shape(Vector2(buttons_width, buttons_height))
                                            .adjust_for_shape()
                                            .build(),
                                            reserved=BUTTONS_COUNT,
                                            margin_ratio=margin_ratio)
        buttons_layout.extend(buttons)

        title_bottom = title.rectangle.position.y
        stats_margin = 15 * scale
        stats_height = title_bottom - buttons_position.y - buttons_height - stats_margin * 2
        stats_position = Vector2(title.rectangle.position.x, title_bottom - stats_margin - stats_height)
        stats_and_flow_rectangle = (RectangleBuilder(self._screen_shape)
                                    .move(stats_position)
                                    .set_shape(Vector2(buttons_width,
                                                       stats_height))
                                    .adjust_for_shape()
                                    .build())

        stats = VerticalLayoutUi(Rectangle.zero(), margin_ratio=.05, reserved=3)
        flow = VerticalLayoutUi(Rectangle.zero(), margin_ratio=.05, reserved=3)
        stats_and_flow = HorizontalLayoutUi(stats_and_flow_rectangle, margin_ratio=0.07, reserved=2)
        stats_and_flow.extend([stats, flow])

        text_data = TextDataBuilder().set_text("...").hints_font().black_colored()

        synchroniser = TextSizeSynchroniser()
        update_stats = self._fill_figure_menu_stats(synchroniser, stats, text_data, figure_type,
                                                    need_strength_and_hardness)
        update_flow = (self._fill_figure_menu_flow(synchroniser, flow, text_data, figure_type)
                       if need_resources else
                       lambda _: None)
        synchroniser.synchronise()

        def update(coord: Vector2Int | Status) -> None:
            update_stats(coord)
            update_flow(coord)
            synchroniser.synchronise()

        self._cell_selector.cell_was_selected.subscribe(update)
        self._moves_maker.board_move_was_made.subscribe(lambda _: update(self._cell_selector.get_coord()))
        self._turn_start_preparations_had_finished.subscribe(lambda: update(self._cell_selector.get_coord()))

        menu = StretcherUi(background)
        menu.extend([
            title,
            stats_and_flow,
            buttons_layout,
        ])

        return menu

    def _fill_figure_menu_stats(self,
                                synchroniser: TextSizeSynchroniser,
                                stats: VerticalLayoutUi,
                                text_data: TextDataBuilder,
                                figure_type: type[fig.Figure],
                                need_strength_and_hardness: bool) -> Callable[[Vector2Int | Status], None]:
        def update_stats(coord: Vector2Int | Status) -> None:
            if coord is MISSING:
                return

            figure = self._session.board[coord].figure
            if not isinstance(figure, figure_type):
                return

            if figure_type.MOVES_BUDGET:
                update_combat_ability(figure)

            if need_strength_and_hardness:
                update_strength(figure, coord)
                update_hardness(figure, coord)

        def update_combat_ability(figure: fig.Figure) -> None:
            if figure.MOVES_BUDGET == 0:
                combat_ability.set_text(':  0')
                return

            spent = self._session.figures_budget.of(figure)
            combat_ability.set_text(self._get_combat_ability_message(figure, spent))

        def update_strength(figure: fig.Figure, coord: Vector2Int) -> None:
            if (movable := figure.FLAGS.get(Movable)) is MISSING:
                return

            base = movable.base_strength
            additional = movable.strength(coord, self._session.board) - base

            strength.set_text(f":  {base}" + (f" + {additional}" if additional > 0 else ""))

        def update_hardness(figure: fig.Figure, coord: Vector2Int) -> None:
            board = self._session.board
            base = min(figure.hardness(coord, board), figure.base_hardness())
            additional = board[coord].hardness(board) - base

            hardness.set_text(f":  {base}" + (f" + {additional}" if additional > 0 else ""))

        if figure_type.MOVES_BUDGET:
            combat_ability = self._append_square_image_and_text_to(stats,
                                                                   self._sprites_loader.load_combat_ability_icon(),
                                                                   text_data.build)
            synchroniser.append(combat_ability)

        if not need_strength_and_hardness:
            return update_stats

        hardness = self._append_square_image_and_text_to(stats,
                                                         self._sprites_loader.load_hardness_icon(),
                                                         text_data.build)
        synchroniser.append(hardness)

        if Movable in figure_type.FLAGS:
            strength = self._append_square_image_and_text_to(stats,
                                                             self._sprites_loader.load_strength_icon(),
                                                             text_data.build)
            synchroniser.append(strength)

        return update_stats

    @staticmethod
    def _get_combat_ability_message(figure: fig.Figure, spent: int) -> str:
        budget = figure.MOVES_BUDGET
        rest = budget - spent

        combat_ability_ratio = rest / budget
        combat_ability = f":  {combat_ability_ratio:.0%}"
        if Movable in figure.FLAGS:
            relocations = math.floor(rest / figure.get_cost_of(Relocation(Vector2Int.zero(), Vector2Int.zero())))
            assaults = math.floor(rest / figure.get_cost_of(Assault(Vector2Int.zero(), Vector2Int.zero())))
            if relocations + assaults > 0:
                return f"{combat_ability} ({relocations}/{assaults})"

        return combat_ability

    def _fill_figure_menu_flow(self,
                               synchroniser: TextSizeSynchroniser,
                               flow: LayoutUi,
                               text_data: TextDataBuilder,
                               figure_type: type[fig.Figure]) -> Callable[[Vector2Int | Status], None]:
        if (changer := figure_type.FLAGS.get(ResourcesChanger)) is MISSING:
            return lambda _: None

        resources = changer.changeable_resources

        if len(resources) < 2:
            flow.append(BoxUi(Rectangle.zero()))

        text_of = {resource: self._append_square_image_and_text_to(flow,
                                                                   self._sprites_loader.load_resource_sprite(resource),
                                                                   text_data.build)
                   for resource in get_resources_types()
                   if resource in resources}

        synchroniser.extend(*text_of.values())

        def update(coord: Vector2Int | Status) -> None:
            if coord is MISSING:
                return

            figure = self._session.board[coord].figure
            if not isinstance(figure, figure_type):
                return

            resources = ResourcesGroup()
            if isinstance(changer, ResourcesAdder):
                resources += changer.get_resources_with_buffs(coord, self._session)
            if isinstance(changer, ResourcesTaker):
                resources -= changer.resources_to_take

            if not resources:
                return

            for resource in resources.not_zero:
                text_of[type(resource)].set_text(f":  {NumberShortener.shorten(resource.amount)}")

        return update

    def _make_figure_menu_button_hint(self,
                                      synchroniser: TextSizeSynchroniser,
                                      button: ButtonUi,
                                      tag: str,
                                      background: Rectangle,
                                      menu_content: Layer,
                                      counter: TagsCounter) -> StretcherUi:
        return self._make_button_hint(self._language.get_name_of_figures_action(tag),
                                      self._get_figure_menu_hint_content_for(tag, synchroniser),
                                      button, background, lambda: menu_content.is_active, counter)

    def _get_figure_menu_hint_content_for(self,
                                          action_tag: str,
                                          synchroniser: TextSizeSynchroniser) -> list[ElementUi]:
        message = self._language.get_figure_menu_hint_for(action_tag)
        message.append("")

        if action_tag in CONVERSIONS:
            conversion = CONVERSIONS[action_tag]
            resources, move_cost = Conversion.conversions()[conversion]
            budget = conversion[0].MOVES_BUDGET
        elif action_tag in COMBINATIONS:
            combination = COMBINATIONS[action_tag]
            resources, move_cost = Combination.combinations()[combination]
            budget = combination[0].MOVES_BUDGET
        elif action_tag in FLAG_OF_RESOURCE_TAKER:
            resources = FIGURE_OF_TAG[action_tag].FLAGS.get(FLAG_OF_RESOURCE_TAKER[action_tag]).cost
            move_cost = FIGURE_OF_TAG[action_tag].get_cost_of(MOVE_OF_TAG[action_tag]())
            budget = FIGURE_OF_TAG[action_tag].MOVES_BUDGET
        else:
            resources = ResourcesGroup()
            move_cost = FIGURE_OF_TAG[action_tag].get_cost_of(MOVE_OF_TAG[action_tag]())
            budget = FIGURE_OF_TAG[action_tag].MOVES_BUDGET

        content_ui: list[ElementUi] = [TextUi.make(self._drawer,
                                                   Rectangle.ones(),
                                                   self._get_text_data_builder_for_hint(line)
                                                   .build())
                                       for line in message]
        self._append_resources(synchroniser, content_ui, resources, combat_ability_cost_ratio=move_cost / budget)

        synchroniser.extend(*(element for element in content_ui
                              if isinstance(element, TextUi)))
        return content_ui

    def _append_resources(self,
                          synchroniser: TextSizeSynchroniser,
                          content_ui: list[ElementUi],
                          resources: ResourcesGroup,
                          *,
                          combat_ability_cost_ratio: float | Status = MISSING) -> None:
        content_ui.append(cost := TextUi.make_with_anchors(self._drawer,
                                                           Rectangle.zero(),
                                                           self._get_text_data_builder_for_hint(
                                                               f"{self._language.get_cost_message()}:"
                                                           ).build(),
                                                           anchor_x=TextUi.LEFT))
        synchroniser.append(cost)

        if combat_ability_cost_ratio is not MISSING:
            layout = HorizontalLayoutUi(Rectangle(Vector2.zero(), Vector2(100, 10)), reserved=2)
            content_ui.append(layout)
            layout.append(BoxUi(Rectangle.zero()), weight=.1)
            synchroniser.append(
                self._append_square_image_and_text_to(
                    layout,
                    self._sprites_loader.load_combat_ability_icon(),
                    self._get_text_data_builder_for_hint(f":  {100 * combat_ability_cost_ratio:.0f}%").build
                )
            )
        for resource in resources:
            if not resource:
                continue

            layout = HorizontalLayoutUi(Rectangle(Vector2.zero(), Vector2(100, 10)), reserved=2)
            content_ui.append(layout)
            layout.append(BoxUi(Rectangle.zero()), weight=.1)
            synchroniser.append(
                self._append_square_image_and_text_to(
                    layout,
                    self._sprites_loader.load_resource_sprite(type(resource)),
                    self._get_text_data_builder_for_hint(f":  {NumberShortener.shorten(resource.amount)}").build
                )
            )

    def _make_button_hint(self,
                          title: str,
                          content: list[ElementUi],
                          button: ButtonUi,
                          background: Rectangle,
                          is_active: Callable[[], bool],
                          counter: TagsCounter) -> StretcherUi:
        hint = self._make_null_hint(title, content, background)

        def get_hint_activity() -> bool:
            if not is_active():
                return False

            fake_click = Click(self._mouse_movement_observer.mouse_position, MouseButtons())
            return button.layer.can_catch(fake_click)

        def set_hint_activity(is_active: bool) -> None:
            hint.layer.set_activity(is_active)
            counter.update_state(title, is_active)

        set_hint_activity(False)
        self._mouse_movement_observer.mouse_was_moved.subscribe(lambda _: set_hint_activity(get_hint_activity()))
        button.was_clicked.subscribe(lambda: set_hint_activity(get_hint_activity()))

        return hint

    def _make_tutorial_hints(self, tutorial_index: int) -> Layer:
        margin = 20
        background = ImageUi.make(self._drawer,
                                  RectangleBuilder(self._screen_shape)
                                  .from_right_up()
                                  .set_shape(Vector2(self._screen_shape.x * 0.2,
                                                     self._screen_shape.x * 0.21))
                                  .move(Vector2.ones() * margin)
                                  .adjust_for_shape()
                                  .build(),
                                  self._sprites_loader.load_background_2_to_3())
        box = BoxUi(background.rectangle)
        hints = list[StretcherUi]()
        for index, content in enumerate(self._language.get_tutorial_hints(tutorial_index)):
            synchroniser = TextSizeSynchroniser()
            box.append(hint := self._make_tutorial_hint(synchroniser, index, content, background.rectangle))
            hints.append(hint)
            hint.layer.set_activity(False)
            synchroniser.synchronise()

        shape = background.rectangle.shape
        position = background.rectangle.position
        top_margin = 10
        width = shape.x / 3
        height = width * .5
        skip = self._make_null_button(self._language.get_next_message())
        skip.set_rectangle(Rectangle(
            position.with_y(position.y - top_margin - height),
            Vector2(width, height)
        ))

        active_hint_index = 0
        hints[active_hint_index].layer.set_activity(True)

        def on_skip_was_clicked() -> None:
            nonlocal active_hint_index

            hints[active_hint_index].layer.set_activity(False)
            active_hint_index += 1

            if active_hint_index == len(hints):
                layer.set_activity(False)
                return

            hints[active_hint_index].layer.set_activity(True)

        skip.was_clicked.subscribe(on_skip_was_clicked)

        layer = Layer.as_multiple([
            box,
            skip,
            background
        ])

        return layer

    def _make_tutorial_hint(self,
                            synchroniser: TextSizeSynchroniser,
                            content_index: int,
                            content: list[str],
                            background: Rectangle) -> StretcherUi:
        content_ui = [TextUi.make(self._drawer,
                                  Rectangle.zero(),
                                  self._get_text_data_builder_for_hint(line)
                                  .build())
                      for line in content]
        synchroniser.extend(*content_ui)
        title = self._language.get_page_message(content_index)
        hint = self._make_null_hint(title, content_ui, background)

        return hint

    def _make_null_hint(self,
                        title: str,
                        content: list[ElementUi],
                        background: Rectangle) -> StretcherUi:
        MIN_LINES_COUNT = 8

        shape = background.shape

        background_left_top = background.position + Vector2.up(shape.y)

        title_height = shape.y / 10
        title_margin = (Vector2(18 * shape.x / 200,
                                -18 * shape.y / 300 - title_height)
                        + background_left_top)
        title_ui = TextUi.make(self._drawer,
                               RectangleBuilder(self._screen_shape)
                               .from_left_bottom()
                               .move(title_margin)
                               .set_shape(Vector2(shape.x - (title_margin.x - background_left_top.x) * 2,
                                                  title_height))
                               .adjust_for_shape()
                               .build(),
                               TextDataBuilder()
                               .set_text(title)
                               .hints_font()
                               .black_colored()
                               .build())

        blank_lines = [TextUi.make(self._drawer,
                                   Rectangle.zero(),
                                   self._get_text_data_builder_for_hint(" ")
                                   .build())
                       ] * (MIN_LINES_COUNT - len(content))
        content = blank_lines[:len(blank_lines) // 2] + content + blank_lines[len(blank_lines) // 2:]
        scale = shape.y / 225
        bottom_margin = 20 * scale
        top_margin = 10 * scale
        content_margin = Vector2(title_margin.x, background.position.y + bottom_margin)
        content_ui = VerticalLayoutUi(RectangleBuilder(self._screen_shape)
                                      .from_left_bottom()
                                      .move(content_margin)
                                      .set_shape(Vector2(title_ui.rectangle.shape.x,
                                                         title_ui.rectangle.position.y
                                                         - top_margin
                                                         - content_margin.y))
                                      .adjust_for_shape()
                                      .build(),
                                      reserved=len(content))

        for line in content:
            content_ui.append(line)

        stretcher = StretcherUi(background)
        stretcher.append(title_ui)
        stretcher.append(content_ui)
        return stretcher

    @staticmethod
    def _get_text_data_builder_for_hint(line: str) -> TextDataBuilder:
        return (TextDataBuilder()
                .set_text(line or " ")
                .hints_font()
                .black_colored())

    def _bind_layer_to_cell_with_figure_selection(self, layer: Layer, figure: type[fig.Figure]) -> None:
        layer.set_activity(False)

        def set_layer_activity(is_active: bool) -> None:
            layer.set_activity(is_active)
            self._figure_menu_layer_activity_was_set_for.invoke(is_active, figure)

        self._cell_selector.cell_was_unselected.subscribe(lambda: set_layer_activity(False))
        self._cell_selector.cell_was_selected.subscribe(
            lambda coord: set_layer_activity(self._is_ui_needed(coord, figure))
        )

        def on_board_move_was_made(_: ValidMove) -> None:
            if (coord := self._cell_selector.get_coord()) is MISSING:
                set_layer_activity(False)
                return

            return set_layer_activity(self._is_ui_needed(coord, figure))

        self._moves_maker.board_move_was_made.subscribe(on_board_move_was_made)

    def _make_enemy_stats_indication(self) -> Layer:
        scale = self._screen_shape.y / 720
        background_margin = Vector2(10, 10) * scale
        background_shape = Vector2(80, 66) * scale

        background = ImageUi.make(self._drawer,
                                  RectangleBuilder(self._screen_shape)
                                  .from_left_bottom()
                                  .move(background_margin)
                                  .set_shape(background_shape)
                                  .adjust_for_shape()
                                  .build(),
                                  self._sprites_loader.load_background_3_to_2())

        stats_margin = 10 * scale
        stats = VerticalLayoutUi(RectangleBuilder(self._screen_shape)
                                 .from_left_bottom()
                                 .move(background_margin + Vector2.ones() * stats_margin)
                                 .set_shape(background_shape - Vector2.ones() * stats_margin * 2)
                                 .adjust_for_shape()
                                 .build(),
                                 reserved=2)

        synchroniser = TextSizeSynchroniser()
        text_data = TextDataBuilder().set_text("...").hints_font().black_colored()
        hardness = self._append_square_image_and_text_to(stats,
                                                         self._sprites_loader.load_hardness_icon(),
                                                         text_data.build)
        synchroniser.append(hardness)

        strength = self._append_square_image_and_text_to(stats,
                                                         self._sprites_loader.load_strength_icon(),
                                                         text_data.build)
        synchroniser.append(strength)

        layer = Layer.as_multiple([
            stats,
            background,
        ])

        def on_cell_was_selected(coord: Vector2Int) -> None:
            board = self._session.board
            master = self._session.master
            cell = board[coord]

            hardness_value = cell.hardness(board)
            movable = cell.figure.FLAGS.get(Movable)
            strength_value = movable.strength(coord, board) if movable else 0

            if (cell.owner is master.current_player
                    or hardness_value == strength_value == 0):
                layer.set_activity(False)
                return

            layer.set_activity(True)
            hardness.set_text(f": {hardness_value}")
            strength.set_text(f": {strength_value}")
            synchroniser.synchronise()

        layer.set_activity(False)
        self._cell_selector.cell_was_selected.subscribe(on_cell_was_selected)
        self._cell_selector.cell_was_unselected.subscribe(lambda: layer.set_activity(False))
        return layer

    def _make_activatable_figure_action_button(self,
                                               action_tag: str,
                                               action_maker: Callable[[], ButtonPressAction]) -> ButtonUi:
        button, white = self._make_figure_action_button(action_tag)
        active = white.colored_in(ACTIVE_BUTTON)
        self._make_button_activatable(button, active, action_maker,
                                      lambda action: isinstance(action, type(action_maker())),
                                      lambda: self._validate_figure_action(action_tag))
        return button

    def _make_button_activatable(self,
                                 button: ButtonUi,
                                 active: Sprite,
                                 action_maker: Callable[[], ButtonPressAction],
                                 is_target_action: Callable[[InputAction], bool],
                                 is_available: Callable[[], bool] = lambda *_: True,
                                 on_button_was_set_not_active: Callable[[InputAction, bool], None] = lambda *_: None
                                 ) -> Callable[[], None]:
        image = button.image
        not_active = image.sprite

        def set_active() -> None:
            if not is_available():
                return

            image.set_sprite(active)
            self._button_press_action_happened.invoke(action_maker())

        def set_not_active(action: InputAction, is_last: bool) -> None:
            if not is_target_action(action):
                return
            if any(map(is_target_action, self._actions_reader.actions)):
                return

            image.set_sprite(not_active)
            on_button_was_set_not_active(action, is_last)

        button.was_clicked.subscribe(set_active)
        self._actions_reader.action_was_removed.subscribe(set_not_active)

        return set_active

    def _make_null_button(self, text: str) -> ButtonUi:
        background = self._sprites_loader.load_button_3().colored_in(RECTANGLE_BUTTON)
        text_data = TextData.for_button(text)
        button = ButtonUi.make(self._drawer,
                               Rectangle.ones(),
                               background,
                               self._mouse_movement_observer,
                               text_data)
        return button

    def _make_image_button(self, sprite: Sprite) -> ButtonUi:
        return ButtonUi.make(self._drawer, Rectangle.ones(), sprite,
                             self._mouse_movement_observer)

    def _make_figure_action_button(self, action_tag: str) -> tuple[ButtonUi, Sprite]:
        white = self._sprites_loader.load_action_button_for(action_tag)
        default = white.colored_in(DEFAULT_BUTTON)
        invalid = white.colored_in(INVALID_BUTTON)
        button = self._make_image_button(default)

        def set_validness(coord: Vector2Int | Status) -> None:
            if coord is MISSING:
                return

            if action_tag not in TAGS_OF.get(type(self._session.board[coord].figure), []):
                return

            if not self._validate_figure_action(action_tag):
                button.image.set_sprite(invalid)
                return

            button.image.set_sprite(default
                                    if button.image.sprite.get() is invalid.get() else
                                    button.image.sprite)

        self._cell_selector.cell_was_selected.subscribe(set_validness)
        self._moves_maker.move_was_made.subscribe(lambda *_: set_validness(self._cell_selector.get_coord()))
        self._turn_start_preparations_had_finished.subscribe(lambda: set_validness(self._cell_selector.get_coord()))

        return button, white

    def _validate_figure_action(self, action_tag: str) -> bool:
        coord = self._cell_selector.get_coord()
        assert coord

        player = self._session.master.current_player
        connections = self._session.pulling_connections
        resources = player.resources
        figures_budget = self._session.figures_budget
        cell = self._session.board[coord]
        figure = cell.figure
        flags = figure.FLAGS

        if action_tag == ARTILLERY_INITIATE_PULLING:
            return bool(self._session.board
                        .get_neighbors(cell)
                        .with_owner(player)
                        .with_flag(CanPull)
                        .filter(lambda cell: not connections.is_puller(cell.figure)))

        if action_tag == ARTILLERY_TERMINATE_PULLING:
            return connections.is_pullable(figure)

        if (WithRestrictedTerrainKinds in flags
                and flags.get(WithRestrictedTerrainKinds).contains_in(cell, board=self._session.board)):
            return False

        if action_tag in (ARTILLERY_ATTACK, HOWITZER_ATTACK, TANK_ATTACK):
            return figures_budget.can_spend(figure, figure.get_cost_of(Attack(Vector2Int.zero(),
                                                                              Vector2Int.zero())))

        if action_tag == GRAD_ATTACK:
            return figures_budget.can_spend(figure, figure.get_cost_of(GradAttack(Vector2Int.zero(),
                                                                                  Vector2Int.zero())))

        if action_tag in CONVERSIONS:
            res, budged = Conversion.conversions()[CONVERSIONS[action_tag]]
            return resources.can_take(res) and figures_budget.can_spend(figure, budged)

        if action_tag in COMBINATIONS:
            res, budged = Combination.combinations()[COMBINATIONS[action_tag]]
            return resources.can_take(res) and figures_budget.can_spend(figure, budged)

        if action_tag == INFANTRY_CAPTURE:
            return figures_budget.can_spend(figure, figure.get_cost_of(Capture(Vector2Int.zero(),
                                                                               Vector2Int.zero())))

        if action_tag == LAUNCH_ORESHNIK:
            return (resources.can_take(flags.get(CanLaunchOreshnik).cost) and
                    figures_budget.can_spend(figure, figure.get_cost_of(OreshnikLaunch(Vector2Int.zero(),
                                                                                       Vector2Int.zero()))))

        assert False

    def _is_ui_needed(self, cell_coord: Vector2Int, figure: type[fig.Figure]) -> bool:
        cell = self._session.board[cell_coord]
        player = self._session.master.current_player
        return (self._is_current_player_need_ui() and
                cell.owner is player and
                type(cell.figure) is figure)  # not isinstance

    def _is_current_player_need_ui(self) -> bool:
        return self._session.master.current_player.need_ui
