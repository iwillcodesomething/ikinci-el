"""Skill klasörünün dışından çalıştırmak için: python3 <skill klasörü>/calistir.py <komut> ...

`python -m ikinciel` yalnızca skill klasöründe çalışır; bu dosya klasörü kendisi yola ekler.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ikinciel.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
