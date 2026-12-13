"""점검 항목 하나의 결과."""
from typing import NamedTuple


class Item(NamedTuple):
    name: str
    ok: bool
    detail: str = ""
