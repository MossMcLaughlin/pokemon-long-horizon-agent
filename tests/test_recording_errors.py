import numpy as np

from pokemon_agent.recording import Recorder


def test_write_failure_stops_recording_without_raising(tmp_path, monkeypatch):
    rec = Recorder(tmp_path, "hdr")
    rec.add_frame(np.zeros((144, 160, 4), np.uint8))

    def full(*a, **k):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("PIL.Image.Image.save", full)
    rec.add_frame(np.ones((144, 160, 4), np.uint8))
    rec.add_frame(np.full((144, 160, 4), 2, np.uint8))
    assert rec.error and "No space" in rec.error
    assert len(rec.entries) == 1
    rec.close()
    assert (tmp_path / "frames.txt").exists()
