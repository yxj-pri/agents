from __future__ import annotations

from .cli import main
from .config import *  # noqa: F401,F403
from .conditions import *  # noqa: F401,F403
from .db import *  # noqa: F401,F403
from .operations import *  # noqa: F401,F403
from .params import *  # noqa: F401,F403
from .sql import *  # noqa: F401,F403
from .tools import *  # noqa: F401,F403


if __name__ == "__main__":
    main()
