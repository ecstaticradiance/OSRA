import os
import json
import time
import hashlib
from datetime import datetime
from typing import Dict, Any, List, Optional

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

LEDGER_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ledger.json")
KEYS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "keys")
PRIVATE_KEY_PATH = os.path.join(KEYS_DIR, "ledger_private.pem")
PUBLIC_KEY_PATH = os.path.join(KEYS_DIR, "ledger_public.pem")


class CryptoLedger:
    """
    D1+D2: Неизменяемый журнал доказательств.
    - Криптографическая цепочка хешей (hash chain): каждый блок содержит хеш предыдущего.
    - Подпись Ed25519 каждого блока.
    - Верификация целостности всей цепочки.
    """

    def __init__(self, ledger_path: str = LEDGER_PATH):
        self.ledger_path = ledger_path
        self._private_key, self._public_key = self._load_or_create_keys()
        self.entries: List[Dict[str, Any]] = self._load()

    # ---------- ключи ----------
    def _load_or_create_keys(self):
        os.makedirs(KEYS_DIR, exist_ok=True)
        if os.path.exists(PRIVATE_KEY_PATH) and os.path.exists(PUBLIC_KEY_PATH):
            with open(PRIVATE_KEY_PATH, "rb") as f:
                private_key = serialization.load_pem_private_key(f.read(), password=None)
            with open(PUBLIC_KEY_PATH, "rb") as f:
                public_key = serialization.load_pem_public_key(f.read())
            return private_key, public_key
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        with open(PRIVATE_KEY_PATH, "wb") as f:
            f.write(private_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ))
        with open(PUBLIC_KEY_PATH, "wb") as f:
            f.write(public_key.public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            ))
        return private_key, public_key

    @property
    def public_key_pem(self) -> bytes:
        return self._public_key.public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    # ---------- хранение ----------
    def _load(self) -> List[Dict[str, Any]]:
        if os.path.exists(self.ledger_path):
            try:
                with open(self.ledger_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def _persist(self):
        tmp = self.ledger_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.entries, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.ledger_path)

    # ---------- добавление и подпись ----------
    def add_entry(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Добавляет запись в цепочку с подписью Ed25519."""
        prev_hash = self.entries[-1]["hash"] if self.entries else "0" * 64

        body = {
            "index": len(self.entries),
            "timestamp": datetime.utcnow().isoformat(),
            "prev_hash": prev_hash,
            "payload": payload,
        }

        # хеш всего тела (без подписи)
        body_json = json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
        entry_hash = hashlib.sha256(body_json).hexdigest()

        # подпись Ed25519 хеша
        signature = self._private_key.sign(entry_hash.encode("utf-8"))

        entry = {
            **body,
            "hash": entry_hash,
            "signature": signature.hex(),
        }
        self.entries.append(entry)
        self._persist()
        return entry

    # ---------- верификация ----------
    def verify(self) -> Dict[str, Any]:
        """Проверяет целостность цепочки и корректность всех подписей."""
        errors = []
        for i, entry in enumerate(self.entries):
            # проверка хеша
            body = {k: entry[k] for k in ("index", "timestamp", "prev_hash", "payload")}
            body_json = json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
            computed = hashlib.sha256(body_json).hexdigest()
            if computed != entry.get("hash"):
                errors.append(f"entry[{i}]: hash mismatch")

            # проверка цепочки
            if i > 0 and entry.get("prev_hash") != self.entries[i - 1].get("hash"):
                errors.append(f"entry[{i}]: broken chain (prev_hash mismatch)")

            # проверка подписи
            try:
                self._public_key.verify(
                    bytes.fromhex(entry.get("signature", "")),
                    entry.get("hash", "").encode("utf-8"),
                )
            except (InvalidSignature, ValueError):
                errors.append(f"entry[{i}]: invalid signature")

        return {
            "valid": len(errors) == 0,
            "entries": len(self.entries),
            "errors": errors,
        }
