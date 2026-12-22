"""The base of every model, and the types that keep decoding forward-compatible."""

from enum import StrEnum
from typing import Annotated, Self, TypeVar

from pydantic import BaseModel, ConfigDict, Field, GetCoreSchemaHandler
from pydantic.alias_generators import to_camel
from pydantic_core import CoreSchema, core_schema

from ._enums import Role, RoleFilter, StatsWindow


class _Text(str):
    """A string with a type of its own, so that type checkers can tell it apart."""

    __slots__ = ()

    def __repr__(self) -> str:
        return f"{type(self).__name__}({super().__repr__()})"

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: type[Self], handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return core_schema.no_info_after_validator_function(
            cls,
            core_schema.str_schema(strict=True),
            serialization=core_schema.plain_serializer_function_ser_schema(
                str.__str__, return_schema=core_schema.str_schema()
            ),
        )


class UnknownValue(_Text):
    """A value this version of the package does not know, exactly as the API sent it.

    The API may add values to its enums. Fields that hold one are typed as
    ``SomeEnum | UnknownValue``, so a new value still decodes, and a type checker
    makes you decide what to do with it::

        match god.status:
            case GodStatus.ACTIVE: ...
            case GodStatus.REMOVED: ...
            case UnknownValue(): ...

    It is a ``str``. Request filters do not accept one.
    """

    __slots__ = ()


class PatchId(_Text):
    """One patch as a stats window, by its ID as the manifest lists it.

    ``window=PatchId("ob49")`` asks for the stats of that patch. In a response it
    stands for any window that is not a ``StatsWindow``. It is a ``str``.
    """

    __slots__ = ()


_E = TypeVar("_E", bound=StrEnum)

# The enum is tried first, so a known string always becomes its member.
_IN_ORDER = Field(union_mode="left_to_right")

Open = Annotated[_E | UnknownValue, _IN_ORDER]
"""An enum in a response: a known member, or the unknown string as it was sent."""

WindowId = Annotated[StatsWindow | PatchId, _IN_ORDER]
"""A window in a response, as a request would name it."""

RequestedRole = Annotated[RoleFilter | Role | UnknownValue, _IN_ORDER]
"""The role filter of a request, as a response repeats it."""

U32 = Annotated[int, Field(ge=0, le=2**32 - 1)]
U64 = Annotated[int, Field(ge=0, le=2**64 - 1)]


class Model(BaseModel):
    """What every response type shares.

    Instances are immutable, fields the package does not know are ignored, and no
    value is coerced: a number sent as a string is an error, not a number.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="ignore",
        strict=True,
        allow_inf_nan=False,
        alias_generator=to_camel,
        validate_by_alias=True,
        validate_by_name=True,
    )
