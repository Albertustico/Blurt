from blurt.store import NoteStore, safe_filename


def test_safe_filename():
    assert safe_filename('a/b:c*d?"e<f>g|h') == "abcdefgh"
    assert safe_filename("ends with dot.") == "ends with dot"


def test_title_renames_file(tmp_path):
    store = NoteStore(tmp_path)
    note = store.new(duration=2.0)
    store.path(note).write_bytes(b"RIFF")
    store.set_title(note, "Call the dentist", by_user=False)
    assert note.file.endswith(" Call the dentist.wav")
    assert store.path(note).exists()


def test_roundtrip_and_trash(tmp_path):
    store = NoteStore(tmp_path)
    note = store.new(duration=1.5)
    store.path(note).write_bytes(b"RIFF")
    store.save()

    reloaded = NoteStore(tmp_path)
    assert [n.id for n in reloaded.notes] == [note.id]

    reloaded.delete(reloaded.notes[0])
    assert NoteStore(tmp_path).notes == []
    assert (tmp_path / ".trash" / note.file).exists()


def test_missing_audio_is_dropped(tmp_path):
    store = NoteStore(tmp_path)
    store.new(duration=1.0)  # never written to disk
    store.save()
    assert NoteStore(tmp_path).notes == []
