"""An allowlist shared by the relay and the local worker. Never accept raw RPC."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

Track = Annotated[str, Field(pattern=r"^@[0-9a-f]{12}$")]
Bar = Annotated[int, Field(ge=1, le=100000)]
Role = Literal["kick", "snare", "bottom", "tom", "oh", "hat", "bass", "rhythm", "lead"]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Info(Request):
    action: Literal["open_player", "current_project", "demo_decisions"]


class Inventory(Request):
    action: Literal["inventory"]
    compact: Literal[True] = True
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=24, ge=1, le=64)


class Screen(Request):
    action: Literal["screen_drums"]
    bpm: float = Field(ge=30, le=300)
    tracks: dict[Role, Annotated[list[Track], Field(min_length=1, max_length=16)]] = (
        Field(min_length=1)
    )
    downbeat_sec: float = Field(default=0, ge=0, le=3600)


class Hits(Request):
    action: Literal["drum_hits"]
    id: str = Field(pattern=r"^review-[a-z0-9_]{8}$")
    first: Bar
    last: Bar
    limit: int = Field(default=24, ge=1, le=48)
    offset: int = Field(default=0, ge=0)


class Notes(Request):
    action: Literal["string_notes"]
    id: str = Field(pattern=r"^review-[a-z0-9_]{8}$")
    limit: int = Field(default=24, ge=1, le=48)
    offset: int = Field(default=0, ge=0)


class Strings(Request):
    action: Literal["strings"]
    instrument: Literal["guitar", "bass"]
    target: Track
    bpm: float = Field(ge=30, le=300)
    first: Bar
    last: Bar
    linked: list[Track] = Field(default_factory=list, max_length=12)
    backing: dict[Role, Track] = Field(default_factory=dict)
    reference: Role | None = None
    compact: Literal[True] = True

    @model_validator(mode="after")
    def window(self):
        if not 0 < (self.last - self.first + 1) * 240 / self.bpm <= 20:
            raise ValueError("Select at most 20 seconds")
        return self


class Move(Request):
    first: Bar
    last: Bar
    bar: Bar
    beat: float = Field(ge=1)
    ms: float


class Propose(Request):
    action: Literal["propose_sections"]
    token: str = Field(min_length=1, max_length=256)
    sections: list[Move] = Field(min_length=1, max_length=32)


type Command = Annotated[
    Info | Inventory | Screen | Hits | Notes | Strings | Propose,
    Field(discriminator="action"),
]
commands = TypeAdapter(Command)
