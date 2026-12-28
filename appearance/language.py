from pathlib import Path

from attrs import frozen

from appearance.UI.number_shortener import NumberShortener
from appearance.figure_action_tags import ARTILLERY_ATTACK, HOWITZER_ATTACK, GRAD_ATTACK, TANK_ATTACK, \
    ARTILLERY_INITIATE_PULLING, ARTILLERY_TERMINATE_PULLING, MOTORIZATION_TO_INFANTRY, CAPITAL_TO_TALL_CAPITAL, \
    CAPITAL_TO_WIDE_CAPITAL, TANK_AND_ARTILLERY_TO_HOWITZER, MOTORIZATION_AND_ARTILLERY_TO_GRAD, PURCHASE_SETTLEMENT, \
    PURCHASE_PRIVATE_LIGHT_FACTORY, PURCHASE_PRIVATE_HEAVY_FACTORY, MOBILISE_TOWN, INFANTRY_CAPTURE, \
    INFANTRY_TO_MOTORIZATION, LAUNCH_ORESHNIK, MOBILISE_SETTLEMENT, INFANTRY_SETTLE
from appearance.settings import Settings
from core.protocols import Figure, Resource
from files import read_meta, read_json
from core.resources import ResourcesGroup

LANGUAGES_FOLDER = Path("data/languages")

LANGUAGE_SECTION_DICT = dict[str, str | list[str]] | list[list[list[str]]]
LANGUAGE_DICT = dict[str, LANGUAGE_SECTION_DICT | dict[str, LANGUAGE_SECTION_DICT]]

LANGUAGES_META_DICT = dict[str, str]

_FIGURES = "figures"

_RESOURCES = "resources"

_HINTS = "hints"
_CREATION = "creation"
_FIGURES_MENU = "figures_menu"
_TUTORIALS = "tutorials"

_MAPS_LOCALIZATION = "maps"

_UI = "ui"
_END_TURN_BTN = "END_TURN_BTN"
_PLAYERS_TURN_TEXT = "PLAYERS_TURN_TEXT"
_TO_MOTORIZATION = "TO_MOTORIZATION"
_CAPTURE = "CAPTURE"
_TO_INFANTRY = "TO_INFANTRY"
_ATTACK = "ATTACK"
_INITIATE_PULLING = "INITIATE_PULLING"
_TERMINATE_PULLING = "TERMINATE_PULLING"
_TO_TALL_CAPITAL = "TO_TALL_CAPITAL"
_TO_WIDE_CAPITAL = "TO_WIDE_CAPITAL"
_PURCHASE = "PURCHASE"
_MOBILISE = "MOBILISE"
_SETTLE = "SETTLE"
_COMBINE = "COMBINE"
_LAUNCH_ORESHNIK = "LAUNCH_ORESHNIK"
_COMBAT_ABILITY = "COMBAT_ABILITY"
_STRENGTH = "STRENGTH"
_HARDNESS = "HARDNESS"
_COST = "COST"
_YOU_WON = "YOU_WON"
_TO_NEXT_LEVEL = "TO_NEXT_LEVEL"
_PAGE = "PAGE"
_NEXT = "NEXT"
_PLAYERS_TOP = "PLAYERS_TOP"
_TERRITORIES = "TERRITORIES"
_ECONOMY = "ECONOMY"

_MUSIC_VOLUME = "MUSIC_VOLUME"
_VOICE_VOLUME = "VOICE_VOLUME"
_EFFECTS_VOLUME = "EFFECTS_VOLUME"
_SELECTED_LANGUAGE = "SELECTED_LANGUAGE"
_SCREEN = "SCREEN"
_FULLSCREEN = "FULLSCREEN"
_WINDOWED = "WINDOWED"
_CUSTOM = "CUSTOM"
_WIDTH = "WIDTH"
_HEIGHT = "HEIGHT"
_AUDIO = "AUDIO"
_GRAPHICS = "GRAPHICS"
_OTHER = "OTHER"
_NEED_TO_PLAY_BOT_MOVE_ANIMATIONS = "NEED_TO_PLAY_BOT_MOVE_ANIMATIONS"
_ON = "ON"
_OFF = "OFF"
_APPLY = "APPLY"
_ADD_PLAYER = "ADD_PLAYER"
_FILL_HINT = "FILL_HINT"
_PLAYERS_NAME = "PLAYERS_NAME"
_CLEAR = "CLEAR"
_PLAYERS_MODE = "PLAYERS_MODE"
_PLAYERS_MODE_STATES = "PLAYERS_MODE_STATES"
_PLAYERS_MODE_RANDOM = "PLAYERS_MODE_RANDOM"
_COUNT = "COUNT"

_SELECTED_PLAYERS = "SELECTED_PLAYERS"
_NO_PLAYERS_SELECTED = "NO_PLAYERS_SELECTED"

_PLAY = "PLAY"
_CAMPAIGN = "CAMPAIGN"
_MAPS = "MAPS"
_EXIT = "EXIT"
_AUTHORS = "AUTHORS"
_CYBER_DILF_ROLES = "CYBER_DILF_ROLES"
_DIVAN_ROLES = "DIVAN_ROLES"
_SETTINGS = "SETTINGS"
_BACK = "BACK"

_PAUSE = "PAUSE"
_CONTINUE = "CONTINUE"
_SAVE_AND_QUIT = "SAVE_AND_QUIT"
_QUIT_WITHOUT_SAVING = "QUIT_WITHOUT_SAVING"
_RESTART_LEVEL = "RESTART_LEVEL"
_MAKE_NEW_MAP = "MAKE_NEW_MAP"
_LOAD_EXISTING_MAP = "LOAD_EXISTING_MAP"
_MAP_EDITOR = "MAP_EDITOR"
_OPEN_FILE_IN_EXPLORER = "OPEN_FILE_IN_EXPLORER"
_SHARE_ONLINE = "SHARE_ONLINE"

_LOADING = "loading"
_MAP_LOADING = "MAP_LOADING"
_INTERMEDIATE_PREPARING = "INTERMEDIATE_PREPARING"
_UI_MAKING = "UI_MAKING"
_SPRITE_LOADING = "SPRITE_LOADING"

_LANGUAGE_TAG_FOR = {
    ARTILLERY_ATTACK: _ATTACK,
    HOWITZER_ATTACK: _ATTACK,
    GRAD_ATTACK: _ATTACK,
    TANK_ATTACK: _ATTACK,
    ARTILLERY_INITIATE_PULLING: _INITIATE_PULLING,
    ARTILLERY_TERMINATE_PULLING: _TERMINATE_PULLING,
    MOTORIZATION_TO_INFANTRY: _TO_INFANTRY,
    CAPITAL_TO_TALL_CAPITAL: _TO_TALL_CAPITAL,
    CAPITAL_TO_WIDE_CAPITAL: _TO_WIDE_CAPITAL,
    TANK_AND_ARTILLERY_TO_HOWITZER: _COMBINE,
    MOTORIZATION_AND_ARTILLERY_TO_GRAD: _COMBINE,
    PURCHASE_SETTLEMENT: _PURCHASE,
    PURCHASE_PRIVATE_LIGHT_FACTORY: _PURCHASE,
    PURCHASE_PRIVATE_HEAVY_FACTORY: _PURCHASE,
    MOBILISE_TOWN: _MOBILISE,
    MOBILISE_SETTLEMENT: _MOBILISE,
    INFANTRY_SETTLE: _SETTLE,
    INFANTRY_CAPTURE: _CAPTURE,
    INFANTRY_TO_MOTORIZATION: _TO_MOTORIZATION,
    LAUNCH_ORESHNIK: _LAUNCH_ORESHNIK,
}


@frozen
class Language:
    @classmethod
    def languages(cls) -> list[str]:
        meta: LANGUAGES_META_DICT = read_meta(LANGUAGES_FOLDER)
        return list(meta)

    @classmethod
    def from_meta(cls) -> "Language":
        meta: LANGUAGES_META_DICT = read_meta(LANGUAGES_FOLDER)
        settings = Settings.open()
        file = LANGUAGES_FOLDER / meta[settings.selected_language]
        json = read_json(file)
        messages = {
            _UI: Section(json[_UI]),
            _MAPS_LOCALIZATION: Section(json[_MAPS_LOCALIZATION]),
            _RESOURCES: Section(json[_RESOURCES]),
            _FIGURES: Section(json[_FIGURES]),
            _LOADING: Section(json[_LOADING]),
            _HINTS: {
                _CREATION: HintSection(json[_HINTS][_CREATION]),
                _FIGURES_MENU: HintSection(json[_HINTS][_FIGURES_MENU]),
                _TUTORIALS: json[_HINTS][_TUTORIALS]
            }
        }
        return cls(messages)

    _messages: LANGUAGE_DICT

    @property
    def _figures(self) -> LANGUAGE_SECTION_DICT:
        return self._messages[_FIGURES]

    @property
    def _resources(self) -> LANGUAGE_SECTION_DICT:
        return self._messages[_RESOURCES]

    @property
    def _ui(self) -> LANGUAGE_SECTION_DICT:
        return self._messages[_UI]

    @property
    def _maps(self) -> LANGUAGE_SECTION_DICT:
        return self._messages[_MAPS_LOCALIZATION]

    @property
    def _loading(self) -> LANGUAGE_SECTION_DICT:
        return self._messages[_LOADING]

    @property
    def _hints(self) -> dict[str, LANGUAGE_SECTION_DICT]:
        return self._messages[_HINTS]

    def get_figure_name(self, figure: type[Figure]) -> str:
        return self._figures.get(figure.__name__, figure.__name__)

    def get_resource_name(self, resource: type[Resource]) -> str:
        return self._resources.get(resource.__name__, resource.__name__)

    def get_map_loading_message(self) -> str:
        return self._loading[_MAP_LOADING]

    def get_intermediate_preparing_message(self) -> str:
        return self._loading[_INTERMEDIATE_PREPARING]

    def get_ui_making_message(self) -> str:
        return self._loading[_UI_MAKING]

    def get_sprite_loading_message(self) -> str:
        return self._loading[_SPRITE_LOADING]

    def get_play_message(self) -> str:
        return self._ui[_PLAY]

    def get_campaign_message(self) -> str:
        return self._ui[_CAMPAIGN]

    def get_maps_message(self) -> str:
        return self._ui[_MAPS]

    def get_exit_message(self) -> str:
        return self._ui[_EXIT]

    def get_authors_message(self) -> str:
        return self._ui[_AUTHORS]

    def get_cyber_dilf_roles(self) -> list[str]:
        return self._ui[_CYBER_DILF_ROLES]

    def get_divan_roles(self) -> list[str]:
        return self._ui[_DIVAN_ROLES]

    def get_settings_message(self) -> str:
        return self._ui[_SETTINGS]

    def get_back_message(self) -> str:
        return self._ui[_BACK]

    def get_pause_message(self) -> str:
        return self._ui[_PAUSE]

    def get_continue_message(self) -> str:
        return self._ui[_CONTINUE]

    def get_save_and_quit_message(self) -> str:
        return self._ui[_SAVE_AND_QUIT]

    def get_quit_without_saving_message(self) -> str:
        return self._ui[_QUIT_WITHOUT_SAVING]

    def get_restart_level_message(self) -> str:
        return self._ui[_RESTART_LEVEL]

    def get_make_new_map_message(self) -> str:
        return self._ui[_MAKE_NEW_MAP]

    def get_load_existing_map_message(self) -> str:
        return self._ui[_LOAD_EXISTING_MAP]

    def get_map_editor_message(self) -> str:
        return self._ui[_MAP_EDITOR]

    def get_open_file_in_explorer_message(self) -> str:
        return self._ui[_OPEN_FILE_IN_EXPLORER]

    def get_share_online_message(self) -> str:
        return self._ui[_SHARE_ONLINE]

    def get_end_turn_message(self) -> str:
        return self._ui[_END_TURN_BTN]

    def get_name_of_figures_action(self, action_tag: str) -> str:
        return self._ui[_LANGUAGE_TAG_FOR[action_tag]]

    def get_message_from_resource(self, resource: Resource) -> str:
        amount = NumberShortener.shorten(resource.amount)
        return f"{self.get_resource_name(type(resource))}: {amount}"

    def get_cost_message(self) -> str:
        return self._ui[_COST]

    def get_cost(self, resources: ResourcesGroup) -> list[str]:
        assert resources

        message = [f"{self._ui[_COST]}:"]
        message.extend([f"    {self.get_message_from_resource(resource)}"
                        for resource in resources
                        if resource.amount != 0])

        return message

    def get_you_won_message(self) -> str:
        return self._ui[_YOU_WON]

    def get_to_next_level_message(self) -> str:
        return self._ui[_TO_NEXT_LEVEL]

    def get_page_message(self, page_index: int) -> str:
        return f"{self._ui[_PAGE]} {page_index + 1}"

    def get_next_message(self) -> str:
        return self._ui[_NEXT]

    def get_player_top_message(self) -> str:
        return self._ui[_PLAYERS_TOP]

    def get_territories_message(self) -> str:
        return self._ui[_TERRITORIES]

    def get_economy_message(self) -> str:
        return self._ui[_ECONOMY]

    def get_music_volume_message(self) -> str:
        return self._ui[_MUSIC_VOLUME]

    def get_voice_volume_message(self) -> str:
        return self._ui[_VOICE_VOLUME]

    def get_effects_volume_message(self) -> str:
        return self._ui[_EFFECTS_VOLUME]

    def get_selected_language_message(self) -> str:
        return self._ui[_SELECTED_LANGUAGE]

    def get_audio_message(self) -> str:
        return self._ui[_AUDIO]

    def get_graphics_message(self) -> str:
        return self._ui[_GRAPHICS]

    def get_screen_message(self) -> str:
        return self._ui[_SCREEN]

    def get_fullscreen_message(self) -> str:
        return self._ui[_FULLSCREEN]

    def get_windowed_message(self) -> str:
        return self._ui[_WINDOWED]

    def get_custom_message(self) -> str:
        return self._ui[_CUSTOM]

    def get_width_message(self) -> str:
        return self._ui[_WIDTH]

    def get_height_message(self) -> str:
        return self._ui[_HEIGHT]

    def get_other_message(self) -> str:
        return self._ui[_OTHER]

    def get_on_message(self) -> str:
        return self._ui[_ON]

    def get_off_message(self) -> str:
        return self._ui[_OFF]

    def get_need_to_play_bot_move_animations_message(self) -> str:
        return self._ui[_NEED_TO_PLAY_BOT_MOVE_ANIMATIONS]

    def get_apply_message(self) -> str:
        return self._ui[_APPLY]

    def get_players_name_message(self) -> str:
        return self._ui[_PLAYERS_NAME]

    def get_clear_message(self) -> str:
        return self._ui[_CLEAR]

    def get_add_player_message(self) -> str:
        return self._ui[_ADD_PLAYER]

    def get_fill_hint_message(self) -> str:
        return self._ui[_FILL_HINT]

    def get_players_mode_message(self) -> str:
        return self._ui[_PLAYERS_MODE]

    def get_players_mode_states_message(self) -> str:
        return self._ui[_PLAYERS_MODE_STATES]

    def get_players_mode_random_message(self) -> str:
        return self._ui[_PLAYERS_MODE_RANDOM]

    def get_count_message(self) -> str:
        return self._ui[_COUNT]

    def get_creation_hint(self, figure: type[Figure]) -> list[str]:
        return self._hints[_CREATION][figure.__name__]

    def get_figure_menu_hint_for(self, action_tag: str) -> list[str]:
        message = self._hints[_FIGURES_MENU][action_tag]
        return message

    def get_tutorial_hints(self, tutorial_index: int) -> list[list[str]]:
        return self._hints[_TUTORIALS][tutorial_index]

    def get_selected_players_message(self, selected_players: int) -> str:
        if selected_players == 0:
            return self._ui[_NO_PLAYERS_SELECTED]

        return f"{self._ui[_SELECTED_PLAYERS]}: {selected_players}."

    def has_figure(self, figure: type[Figure]) -> bool:
        return figure.__name__ in self._figures

    def localise_map_name(self, map_name: str) -> str:
        return self._maps.get(map_name, map_name)


class Section(dict[str, str]):
    def __getitem__(self, key: str) -> str:
        if key not in self:
            print(f"No message for [{key}] key.")
            return key

        return super().__getitem__(key)


class HintSection(dict[str, list[str]]):
    def __getitem__(self, key: str) -> list[str]:
        if key not in self:
            print(f"No message for [{key}] key.")
            return [key]

        return super().__getitem__(key)
