"""A minimal stand-in for the ``streamlit`` module used to execute page scripts without a browser.

Widgets return their default values; layout helpers return context managers. It records output calls so tests
can assert a page rendered something and did not call ``st.error``. It validates nothing about real Streamlit.
"""

import sys
import types
from contextlib import nullcontext


class Stop(Exception):
    pass


class _Ctx:
    """Layout container: usable as a context manager and delegates widget/output calls to the fake module."""

    def __init__(self, st=None):
        self._st = st

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __getattr__(self, name):
        if name.startswith("__") or self._st is None:
            raise AttributeError(name)
        return getattr(self._st, name)


class FakeStreamlit(types.ModuleType):
    Stop = Stop

    def __init__(self):
        super().__init__("streamlit")
        self.calls: list[str] = []
        self.errors: list[str] = []
        self.session_state: dict = {}
        self.downloads: dict = {}
        self.overrides: dict = {}
        self.sidebar = _Ctx(self)

    # --- caching: passthrough decorators
    def cache_data(self, *a, **k):
        if a and callable(a[0]):
            return a[0]
        return lambda f: f

    cache_resource = cache_data

    # --- layout
    def columns(self, spec, **k):
        n = spec if isinstance(spec, int) else len(spec)
        return [_Ctx(self) for _ in range(n)]

    def container(self, *a, **k):
        return _Ctx(self)

    def tabs(self, labels):
        return [_Ctx(self) for _ in labels]

    def expander(self, *a, **k):
        return _Ctx(self)

    def spinner(self, *a, **k):
        return nullcontext()

    # --- widgets (return defaults)
    def _pick(self, label, default):
        return self.overrides.get(label, default)

    def slider(self, label, min_value=0, max_value=100, value=None, *a, **k):
        v = value if value is not None else min_value
        return self._pick(label, v)

    def select_slider(self, label, options=(), value=None, **k):
        return self._pick(label, value if value is not None else list(options)[0])

    def selectbox(self, label, options=(), index=0, **k):
        opts = list(options)
        return self._pick(label, opts[index] if opts else None)

    def radio(self, label, options=(), **k):
        return self._pick(label, list(options)[0])

    def multiselect(self, label, options=(), default=None, **k):
        return self._pick(label, list(default) if default is not None else [])

    def toggle(self, label, value=False, **k):
        return self._pick(label, value)

    def button(self, label=None, *a, **k):
        return bool(self._pick(label, False))

    def download_button(self, label, data=None, *a, **k):
        assert data is not None and len(data) > 0, f"empty download: {label}"
        self.calls.append(f"download:{label}")
        self.downloads[label] = data
        return False

    # --- output
    def error(self, msg, *a, **k):
        self.errors.append(str(msg))
        self.calls.append("error")

    def stop(self):
        raise Stop

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)

        def call(*a, **k):
            self.calls.append(name)
            return None

        return call


def install(monkeypatch):
    st = FakeStreamlit()
    monkeypatch.setitem(sys.modules, "streamlit", st)
    return st
