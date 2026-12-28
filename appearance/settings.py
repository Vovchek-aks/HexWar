from pathlib import Path

from attrs import frozen

from files import read_json, write_json
from mathematics.vector import Vector2Int
from screen_shape_size_getter import get_screen_shape

SETTINGS_FILE = Path("data/settings.json")

SECTION = dict[str, float | str | bool]
SETTINGS = dict[str, SECTION | dict[str, SECTION]]

LANGUAGE = "language"
SELECTED = "SELECTED"

AUDIO = "audio"
MUSIC = "music"
VOICE = "voice"
EFFECTS = "effects"
VOLUME = "VOLUME"

GRAPHICS = "graphics"
SCREEN = "screen"
WIDTH = "WIDTH"
HEIGHT = "HEIGHT"
MODE = "MODE"
WINDOWED = "WINDOWED"
FULLSCREEN = "FULLSCREEN"
CUSTOM = "CUSTOM"

ANIMATIONS = "animations"
NEED_TO_PLAY_BOT_MOVE_ANIMATIONS = "NEED_TO_PLAY_BOT_MOVE_ANIMATIONS"


@frozen
class Settings:
    @classmethod
    def open(cls) -> "Settings":
        settings = read_json(SETTINGS_FILE)
        return cls(settings)

    @classmethod
    def from_keys(cls, keys: dict[str, str | float]) -> "Settings":
        settings = {
            LANGUAGE: {
                SELECTED: keys[LANGUAGE]
            },
            ANIMATIONS: {
                NEED_TO_PLAY_BOT_MOVE_ANIMATIONS: keys[NEED_TO_PLAY_BOT_MOVE_ANIMATIONS]
            },
            AUDIO: {
                MUSIC: {
                    VOLUME: keys[MUSIC]
                },
                VOICE: {
                    VOLUME: keys[VOICE]
                },
                EFFECTS: {
                    VOLUME: keys[EFFECTS]
                }
            },
            GRAPHICS: {
                SCREEN: {
                    WIDTH: keys[WIDTH],
                    HEIGHT: keys[HEIGHT],
                    MODE: keys[MODE]
                }
            }
        }
        return cls(settings)

    _settings: SETTINGS

    @property
    def selected_language(self) -> str:
        return self._settings[LANGUAGE][SELECTED]

    @property
    def music_volume(self) -> float:
        return self._audio[MUSIC][VOLUME]

    @property
    def voice_volume(self) -> float:
        return self._audio[VOICE][VOLUME]

    @property
    def effects_volume(self) -> float:
        return self._audio[EFFECTS][VOLUME]

    @property
    def mode(self) -> str:
        return self._graphics[SCREEN][MODE]

    @property
    def is_windowed(self) -> bool:
        return self.mode == WINDOWED

    @property
    def is_fullscreen(self) -> bool:
        return self.mode == FULLSCREEN

    @property
    def is_custom_screen(self) -> bool:
        return self.mode == CUSTOM

    @property
    def need_to_play_bot_move_animations(self) -> bool:
        return self._settings[ANIMATIONS][NEED_TO_PLAY_BOT_MOVE_ANIMATIONS]

    @property
    def screen_shape(self) -> Vector2Int:
        if self.is_fullscreen:
            return get_screen_shape()

        width = self._graphics[SCREEN][WIDTH]
        height = self._graphics[SCREEN][HEIGHT]
        return Vector2Int(width, height)

    @property
    def _audio(self) -> dict[str, SECTION]:
        return self._settings[AUDIO]

    @property
    def _graphics(self) -> dict[str, SECTION]:
        return self._settings[GRAPHICS]

    def save(self) -> None:
        write_json(self._settings, SETTINGS_FILE)
