from attrs import frozen, field

from observer import Event, OnEventSubscriber


@frozen
class TagsCounter:
    _tags: set[str] = field(factory=set)

    _last_tag_left: Event[str, None] = field(init=False, factory=Event)
    _first_tag_arrived: Event[str, None] = field(init=False, factory=Event)
    _tag_arrived: Event[str, None] = field(init=False, factory=Event)
    _tag_left: Event[str, None] = field(init=False, factory=Event)
    _tags_count_had_changed: Event[int, None] = field(init=False, factory=Event)

    @property
    def last_tag_left(self) -> OnEventSubscriber[str, None]:
        return self._last_tag_left.subscriber

    @property
    def first_tag_arrived(self) -> OnEventSubscriber[str, None]:
        return self._first_tag_arrived.subscriber

    @property
    def tag_arrived(self) -> OnEventSubscriber[str, None]:
        return self._tag_arrived.subscriber

    @property
    def tag_left(self) -> OnEventSubscriber[str, None]:
        return self._tag_left.subscriber

    @property
    def tags_count_had_changed(self) -> OnEventSubscriber[int, None]:
        return self._tags_count_had_changed.subscriber

    def update_state(self, tag: str, state: bool, *, is_strict: bool = False) -> None:
        if state:
            self.come(tag, is_strict=is_strict)
            return

        self.leave(tag, is_strict=is_strict)

    def come(self, tag: str, *, is_strict: bool = False) -> None:
        assert not (is_strict and tag in self._tags)

        if not self._tags:
            self._first_tag_arrived.invoke(tag)

        if tag in self._tags:
            return

        self._tags.add(tag)
        self._tags_count_had_changed.invoke(len(self._tags))
        self._tag_arrived.invoke(tag)

    def leave(self, tag: str, *, is_strict: bool = False) -> None:
        assert not (is_strict and tag not in self._tags)

        if tag not in self._tags:
            return

        self._tag_left.invoke(tag)
        self._tags.remove(tag)
        self._tags_count_had_changed.invoke(len(self._tags))
        if not self._tags:
            self._last_tag_left.invoke(tag)
