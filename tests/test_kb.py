import pytest

from evalharness.kb import all_chunks, load_kb, parse_document


def test_load_kb_has_expected_documents():
    docs = load_kb()
    assert len(docs) >= 15
    assert "refund-policy" in docs
    assert docs["plans-and-pricing"].title == "Plans and Pricing"


def test_document_ids_match_file_names():
    from evalharness import KB_DIR

    for file in KB_DIR.glob("*.md"):
        doc = parse_document(file.read_text(), source=str(file))
        assert doc.id == file.stem


def test_chunks_are_split_by_heading_and_self_describing():
    doc = load_kb()["plans-and-pricing"]
    headings = [c.heading for c in doc.chunks]
    assert headings[:5] == ["Plans and Pricing", "Free", "Plus", "Team", "Enterprise"]
    team = next(c for c in doc.chunks if c.heading == "Team")
    # Chunk carries its context so it is meaningful on its own.
    assert team.text.startswith("Plans and Pricing - Team")
    assert "$12" in team.text
    assert team.chunk_id == "plans-and-pricing#3"


def test_all_chunk_ids_unique():
    chunks = all_chunks(load_kb())
    ids = [c.chunk_id for c in chunks]
    assert len(ids) == len(set(ids))
    assert all(c.text.strip() for c in chunks)


def test_missing_front_matter_raises():
    with pytest.raises(ValueError, match="front matter"):
        parse_document("# No header\ntext")


def test_missing_title_raises():
    with pytest.raises(ValueError, match="title"):
        parse_document("---\nid: x\n---\nbody")


def test_load_kb_rejects_duplicate_ids(tmp_path):
    for name in ("a.md", "b.md"):
        (tmp_path / name).write_text("---\nid: same\ntitle: T\n---\nbody")
    with pytest.raises(ValueError, match="duplicate"):
        load_kb(tmp_path)


def test_load_kb_empty_dir_raises(tmp_path):
    with pytest.raises(ValueError, match="no knowledge-base"):
        load_kb(tmp_path)
