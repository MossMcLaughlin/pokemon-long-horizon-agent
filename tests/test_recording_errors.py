import numpy as np

from pokemon_agent.recording import Recorder


def test_write_failure_stops_recording_without_raising(tmp_path, monkeypatch):
    monkeypatch.setattr("pokemon_agent.recording.shutil.which", lambda _: None)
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


def test_frames_deleted_only_after_successful_encode(tmp_path, monkeypatch):
    import subprocess

    import pokemon_agent.recording as recording

    def fake_ffmpeg(cmd, cwd, check):
        (tmp_path / "video.mp4").write_bytes(b"mp4")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(recording.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(recording.subprocess, "run", fake_ffmpeg)
    rec = Recorder(tmp_path, "hdr")
    rec.add_frame(np.zeros((144, 160, 4), np.uint8))
    assert rec.close() == tmp_path / "video.mp4"
    assert not (tmp_path / "frames").exists()


def test_frames_kept_when_encode_fails(tmp_path, monkeypatch):
    import subprocess

    import pokemon_agent.recording as recording

    monkeypatch.setattr(recording.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(recording.subprocess, "run", lambda cmd, cwd, check: subprocess.CompletedProcess(cmd, 1))
    rec = Recorder(tmp_path, "hdr")
    rec.add_frame(np.zeros((144, 160, 4), np.uint8))
    assert rec.close().name == "make_video.sh"
    assert any((tmp_path / "frames").iterdir())
