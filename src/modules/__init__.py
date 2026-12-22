"""حزمة الوحدات. تُحمَّل وحدات QR كسولاً حتى لا تُفرض تبعياتها على بقية الوحدات."""

from importlib import import_module

_EXPORTS = {
    "generate_secure_qr": ".qr_generator",
    "read_and_verify_qr": ".qr_reader",
}


def __getattr__(name: str):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = import_module(module_name, __name__)
    value = getattr(module, name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(_EXPORTS))
