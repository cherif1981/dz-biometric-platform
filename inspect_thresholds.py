import inspect
from src.core import thresholds as T

print("=== exports ===")
print([n for n in dir(T) if not n.startswith("_")])
print()

print("=== Thresholds.__init__ ===")
print(inspect.getsource(T.Thresholds.__init__))
print()

print("=== helpers ===")
for name in dir(T):
    if name.startswith("_"):
        continue
    obj = getattr(T, name)
    if callable(obj) and name != "Thresholds":
        try:
            print(f"--- {name} ---")
            print(inspect.getsource(obj))
        except Exception as e:
            print(f"(no source: {e})")
