from app.catalog import Catalog


def test_catalog_loads(catalog: Catalog) -> None:
    assert len(catalog.all()) > 0


def test_catalog_get_and_search(catalog: Catalog) -> None:
    first = catalog.all()[0]
    assert catalog.get(first.sku) is first
    assert catalog.get(first.sku.lower()) is first
    results = catalog.search(first.name[:3])
    assert first in results


def test_catalog_brief(catalog: Catalog) -> None:
    brief = catalog.brief_bn()
    for p in catalog.all():
        assert p.sku in brief
