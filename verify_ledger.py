#!/usr/bin/env python3
"""
D3: Автономный верификатор криптографического журнала доказательств.

Использование:
    python verify_ledger.py                  # проверить стандартный ledger.json
    python verify_ledger.py --file path.json # проверить другой файл
"""
import argparse
import sys
from core.ledger import CryptoLedger


def main():
    parser = argparse.ArgumentParser(description="Проверка целостности журнала доказательств Advisor")
    parser.add_argument("--file", default=None, help="Путь к файлу журнала (по умолчанию ledger.json)")
    parser.add_argument("--show", action="store_true", help="Вывести краткое содержимое записей")
    args = parser.parse_args()

    try:
        ledger = CryptoLedger(args.file) if args.file else CryptoLedger()
    except Exception as e:
        print(f"[ERROR] Не удалось открыть журнал: {e}")
        sys.exit(2)

    result = ledger.verify()

    print("=" * 60)
    print(" ADVISOR LEDGER VERIFICATION")
    print("=" * 60)
    print(f"Записей в журнале: {result['entries']}")
    print(f"Статус: {'✅ ЦЕЛОСТНОСТЬ ПОДТВЕРЖДЕНА' if result['valid'] else '❌ НАРУШЕНИЯ ОБНАРУЖЕНЫ'}")

    if result["errors"]:
        print("\nОшибки:")
        for e in result["errors"]:
            print(f"  - {e}")
        sys.exit(1)

    if args.show:
        print("\nЗаписи:")
        for entry in ledger.entries:
            print(f"  [{entry['index']}] hash={entry['hash'][:12]}... "
                  f"time={entry['timestamp']} payload={list(entry['payload'].keys())}")

    sys.exit(0)


if __name__ == "__main__":
    main()
