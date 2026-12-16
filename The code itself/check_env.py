"""Run first:  python check_env.py"""
import importlib, sys

print("Python", sys.version)
for pkg, required in [("numpy", 1), ("pandas", 1), ("scipy", 1), ("yfinance", 1),
                      ("openpyxl", 0), ("matplotlib", 0), ("arch", 0)]:
    try:
        m = importlib.import_module(pkg)
        print(f"  OK   {pkg} {getattr(m, '__version__', '')}")
    except Exception as e:
        tag = "FAIL" if required else "warn"
        note = "" if required else "  (optional: the fallback will be used)"
        print(f"  {tag} {pkg}: {e}{note}")