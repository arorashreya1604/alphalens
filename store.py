import functools
import hashlib
import inspect
import pickle
from datetime import date
from pathlib import Path

FOLDER = Path.home() / "alphalens-cache"


def has_data(result):
    """False for empty tables and missing balance sheets, so they are not saved."""
    if isinstance(result, dict):
        return result.get("shares", 1) > 0
    return len(result) > 0


def save_for_today(function):
    """Keep each download on this computer until tomorrow."""
    code = inspect.getsource(function)

    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        key = hashlib.md5(f"{code}{args}{kwargs}".encode()).hexdigest()
        file = FOLDER / f"{date.today()}-{function.__name__}-{key}.pkl"
        try:
            return pickle.loads(file.read_bytes())
        except Exception:
            pass
        result = function(*args, **kwargs)
        if has_data(result):
            try:
                FOLDER.mkdir(exist_ok=True)
                for old in FOLDER.glob("*.pkl"):
                    if not old.name.startswith(str(date.today())):
                        old.unlink()
                file.write_bytes(pickle.dumps(result))
            except OSError as error:
                print("Could not save data:", error)
        return result

    return wrapper