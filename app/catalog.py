"""Product catalog loader. Reads from data/catalog.json."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "catalog.json"


@dataclass
class Product:
    sku: str
    name: str
    category: str
    price: int
    sizes: list[str]
    colors: list[str]
    description: str
    stock: int

    def format_bn(self, currency: str = "৳") -> str:
        sizes = ", ".join(self.sizes) if self.sizes else "—"
        colors = ", ".join(self.colors) if self.colors else "—"
        return (
            f"🛍️ *{self.name}* (কোড: `{self.sku}`)\n"
            f"দাম: {currency}{self.price}\n"
            f"সাইজ: {sizes}\n"
            f"রং: {colors}\n"
            f"{self.description}"
        )


class Catalog:
    def __init__(self, products: list[Product]):
        self._by_sku: dict[str, Product] = {p.sku: p for p in products}

    @classmethod
    def load(cls, path: Path | None = None) -> Catalog:
        path = path or CATALOG_PATH
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        products = [Product(**p) for p in data.get("products", [])]
        return cls(products)

    def all(self) -> list[Product]:
        return list(self._by_sku.values())

    def get(self, sku: str) -> Product | None:
        return self._by_sku.get(sku.upper())

    def search(self, query: str) -> list[Product]:
        """Case-insensitive substring match across name, category, and sku."""
        q = query.strip().lower()
        if not q:
            return []
        results: list[Product] = []
        for p in self._by_sku.values():
            haystack = f"{p.name} {p.category} {p.sku}".lower()
            if q in haystack:
                results.append(p)
        return results

    def brief_bn(self, currency: str = "৳") -> str:
        """Human-readable list for LLM context."""
        lines = []
        for p in self._by_sku.values():
            lines.append(
                f"- {p.sku}: {p.name} — {currency}{p.price} "
                f"(সাইজ: {'/'.join(p.sizes) or '—'}, রং: {'/'.join(p.colors) or '—'}, "
                f"স্টক: {p.stock})"
            )
        return "\n".join(lines)
