import pytest

from app.storage import LocalFileStorage


def test_saved_files_can_be_read_back_and_deleted(tmp_path):
    storage = LocalFileStorage(tmp_path)
    storage.save("users/alice/documents/d1.pdf", b"%PDF-1.7")
    assert storage.read("users/alice/documents/d1.pdf") == b"%PDF-1.7"
    storage.delete("users/alice/documents/d1.pdf")
    with pytest.raises(FileNotFoundError):
        storage.read("users/alice/documents/d1.pdf")
    storage.delete("users/alice/documents/d1.pdf")          # deleting twice is fine


@pytest.mark.parametrize("path", ["../outside.pdf", "users/../../outside.pdf", "/etc/passwd"])
def test_paths_cannot_escape_the_storage_folder(tmp_path, path):
    with pytest.raises(ValueError):
        LocalFileStorage(tmp_path / "uploads").save(path, b"x")