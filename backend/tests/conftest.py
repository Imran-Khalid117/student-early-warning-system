import os
import tempfile
from pathlib import Path

# Must run before any test imports app.database/app.main.
os.environ.setdefault(
    'DATABASE_URL',
    f"sqlite:///{(Path(tempfile.gettempdir()) / f'ews_pytest_{os.getpid()}.db').as_posix()}",
)
