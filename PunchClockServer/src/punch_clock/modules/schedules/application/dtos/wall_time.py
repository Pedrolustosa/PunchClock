from datetime import time
from typing import Annotated

from pydantic import PlainSerializer

WallTimeText = Annotated[
    time,
    PlainSerializer(lambda value: value.strftime("%H:%M"), return_type=str),
]
