"""Проверка перед работой: версия Python, пакеты из requirements.txt, целостность data/raw.

Запуск из корня проекта: .venv\\Scripts\\python scripts\\check_setup.py
"""
import hashlib
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_SHA256 = {
    "ab_test_users_groups.csv": "a714e06877275ce33194ae9f146b7136b78d8cd610f51bf210ba7006f6031284",
    "ab_test_events.csv": "eb5969db7f84911654f29aecc4997a844597e9862826cf1a44e22788b4cb6bd7",
}


def find_problems():
    if sys.version_info[:2] != (3, 11):
        yield f"Python {sys.version.split()[0]}, а нужен 3.11"

    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if "==" not in line or line.startswith("#"):
            continue
        name, wanted = line.strip().split("==")
        try:
            found = version(name)
        except PackageNotFoundError:
            yield f"{name}: не установлен"
            continue
        if found != wanted:
            yield f"{name}: стоит {found}, нужен {wanted}"

    for name, wanted in RAW_SHA256.items():
        path = ROOT / "data" / "raw" / name
        if not path.exists():
            yield f"data/raw/{name}: файла нет"
        elif hashlib.sha256(path.read_bytes()).hexdigest() != wanted:
            yield f"data/raw/{name}: файл изменён, сумма не совпадает"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    problems = list(find_problems())
    for problem in problems:
        print("ОШИБКА:", problem)
    if problems:
        sys.exit(1)
    print("Всё готово: Python, пакеты и исходные данные в порядке.")
