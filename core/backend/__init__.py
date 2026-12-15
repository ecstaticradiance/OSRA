from core.backend.base import Backend, FieldState
from core.backend.numpy_backend import NumpyBackend

BACKENDS = {
    "numpy": NumpyBackend,
}


def get_backend(name: str = "numpy") -> Backend:
    cls = BACKENDS.get(name)
    if cls is None:
        raise ValueError(f"Unknown backend: {name}. Available: {list(BACKENDS)}")
    return cls()
