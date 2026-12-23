import os, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
folder = tempfile.mkdtemp()                       # tests never touch the real database or cache
os.environ["DATABASE_URL"] = f"sqlite:///{folder}/test.db"
os.environ["CACHE_PATH"] = f"{folder}/cache.db"
