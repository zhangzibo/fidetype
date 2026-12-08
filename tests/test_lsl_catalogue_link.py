"""Check the LSL transport row in the generated public catalogue."""

from fidetype.adapters import registry


def test_lsl_transport_links_to_public_guide():
    catalogue = registry.render_md(registry.collect())
    row, = (line for line in catalogue.splitlines() if line.startswith("| `lsl` |"))
    assert "[docs](lsl.md)" in row
    assert (registry.ROOT / "docs/lsl.md").is_file()
