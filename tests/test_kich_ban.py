"""Kiểm thử công cụ kịch bản → giọng đọc, không cần tải mô hình."""
import csv

import numpy as np
import soundfile as sf

from apps import kich_ban as kb

SCRIPT = """Chương 1 – Mở đầu
[Sáng sớm, một nồi nước dùng phở bốc khói]
Một mảnh vỏ cây khô. Chúng nằm trong nồi phở, rẻ đến mức không ai nghĩ ngợi khi ném vào.
Đó là quế và hồi. Quế trong bếp bạn có phải quế "thật" không?
Chương 2 – Chim quế
[Tranh minh họa]
Năm 2006, người ta dùng vi khuẩn E. coli biến đổi gen. Bí mật vỡ khi châu Âu sang châu Á. Năm 1505, tàu tới Ceylon.
Với lượng quế trong nồi phở, điều này không đáng lo. (Lưu ý cho người làm: không tự đưa con số liều dùng.)
"""


def test_parse_chapters_paragraphs_sentences():
    chs = kb.parse_script(SCRIPT)
    assert [c.number for c in chs] == [1, 2]
    assert chs[0].title == "Mở đầu"
    assert len(chs[0].paragraphs) == 2
    assert [s.text for s in chs[0].paragraphs[0].sentences] == [
        "Một mảnh vỏ cây khô.", "Chúng nằm trong nồi phở, rẻ đến mức không ai nghĩ ngợi khi ném vào."]


def test_stage_directions_and_notes_removed():
    chs = kb.parse_script(SCRIPT)
    all_text = " ".join(p.text for c in chs for p in c.paragraphs)
    assert "[" not in all_text and "Lưu ý" not in all_text
    assert chs[1].paragraphs[1].text == "Với lượng quế trong nồi phở, điều này không đáng lo."


def test_abbreviation_kept_but_vietnamese_letter_ends_sentence():
    sents = [s.text for s in kb.parse_script(SCRIPT)[1].paragraphs[0].sentences]
    assert sents[0] == "Năm 2006, người ta dùng vi khuẩn E. coli biến đổi gen."
    assert sents[1] == "Bí mật vỡ khi châu Âu sang châu Á."
    assert sents[2] == "Năm 1505, tàu tới Ceylon."


def test_dictionary_whole_word_case_insensitive(tmp_path):
    f = tmp_path / "td.txt"
    f.write_text("# chú thích\nceylon = Tích Lan\nPhở = phở\n", encoding="utf-8")
    d = kb.load_dictionary(f)
    assert d["ceylon"] == "Tích Lan"
    assert kb.apply_dictionary("tàu tới Ceylon, CEYLON.", d) == "tàu tới Tích Lan, Tích Lan."
    assert kb.apply_dictionary("vi khuẩn E. coli", d) == "vi khuẩn e cô li"
    assert kb.apply_dictionary("Ceylonese", d) == "Ceylonese"   # không thay giữa từ


def test_prepare_drops_quotes():
    ch = kb.prepare(kb.parse_script(SCRIPT)[0], kb.DEFAULT_DICTIONARY)
    s = ch.paragraphs[1].sentences[1]
    assert s.spoken == "Quế trong bếp bạn có phải quế thật không?"


def test_render_chapter_timeline_and_files(tmp_path):
    sr = 8000
    calls = []

    def fake_speak(text):
        calls.append(text)
        n = int(sr * 0.05 * len(text.split()))
        return np.concatenate([np.zeros(sr // 10), 0.3 * np.ones(n), np.zeros(sr // 10)]).astype(np.float32)

    ch = kb.prepare(kb.parse_script(SCRIPT)[0], kb.DEFAULT_DICTIONARY)
    res = kb.render_chapter(ch, tmp_path, fake_speak, "v", sr=sr, pause_sentence=0.5,
                            pause_paragraph=1.0, mp3=False, log=lambda *_: None)
    marks = res["marks"]
    assert len(marks) == 4 and len(calls) == 4
    assert abs(marks[1].start - marks[0].end - 0.5) < 0.02        # nghỉ giữa câu
    assert abs(marks[2].start - marks[1].end - 1.0) < 0.02        # nghỉ giữa đoạn
    audio, got_sr = sf.read(str(tmp_path / "chuong-01.wav"))
    assert got_sr == sr and abs(len(audio) / sr - res["seconds"]) < 0.01
    assert (tmp_path / "chuong-01-doan-02.wav").is_file()
    srt = (tmp_path / "chuong-01.srt").read_text(encoding="utf-8")
    assert "Một mảnh vỏ cây khô." in srt and "-->" in srt
    with open(tmp_path / "chuong-01-moc.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert rows[3]["doan"] == "2" and rows[3]["cau"] == "2"

    # chạy lại: dùng bản nháp, không đọc lại câu nào
    kb.render_chapter(ch, tmp_path, fake_speak, "v", sr=sr, mp3=False, log=lambda *_: None)
    assert len(calls) == 4


def test_wrap_subtitle_two_lines_max():
    blocks = kb.wrap_subtitle("một " * 40, width=20)
    assert all(b.count("\n") <= 1 for b in blocks)
    assert all(len(line) <= 20 for b in blocks for line in b.split("\n"))


def test_chapter_selection():
    assert kb._parse_chapters("1,3-5") == {1, 3, 4, 5}
    assert kb._parse_chapters(None) is None


def test_mp3_all_and_drop_wav(tmp_path):
    if "MP3" not in sf.available_formats():
        return
    sr = 16000
    ch = kb.prepare(kb.parse_script(SCRIPT)[0], kb.DEFAULT_DICTIONARY)
    res = kb.render_chapter(ch, tmp_path, lambda t: 0.2 * np.ones(sr // 2, dtype=np.float32), "v", sr=sr,
                            mp3_all=True, keep_wav=False, log=lambda *_: None)
    names = sorted(p.name for p in tmp_path.iterdir() if p.is_file())
    assert "chuong-01.mp3" in names and "chuong-01-doan-02.mp3" in names
    assert not any(n.endswith(".wav") for n in names)
    assert all(f.is_file() for f in res["files"])


def test_emotion_tags_kept_for_voice_but_not_subtitles(tmp_path):
    text = "Chương 1 – Thử\n[Cảnh: nồi phở] Ngon quá [cười]. Rồi [Thở dài] thôi.\n"
    ch = kb.prepare(kb.parse_script(text)[0], {})
    spoken = [s.spoken for s in ch.paragraphs[0].sentences]
    assert spoken == ["Ngon quá [cười].", "Rồi [thở dài] thôi."]
    sr = 8000
    kb.render_chapter(ch, tmp_path, lambda t: 0.2 * np.ones(sr // 4, dtype=np.float32), "v", sr=sr, mp3=False,
                      log=lambda *_: None)
    srt = (tmp_path / "chuong-01.srt").read_text(encoding="utf-8")
    assert "[" not in srt and "Ngon quá." in srt


def test_redo_only_chosen_sentences_with_shared_cache(tmp_path):
    sr, calls = 8000, []
    def speak(t):
        calls.append(t)
        return 0.2 * np.ones(sr // 4, dtype=np.float32)
    ch = kb.prepare(kb.parse_script(SCRIPT)[0], kb.DEFAULT_DICTIONARY)
    cache = tmp_path / "nhap"
    kb.render_chapter(ch, tmp_path / "a", speak, "v", sr=sr, mp3=False, cache_dir=cache, log=lambda *_: None)
    assert len(calls) == 4
    kb.render_chapter(ch, tmp_path / "b", speak, "v", sr=sr, mp3=False, cache_dir=cache, log=lambda *_: None)
    assert len(calls) == 4                     # thư mục ra khác, vẫn dùng chung bản nháp
    kb.render_chapter(ch, tmp_path / "b", speak, "v", sr=sr, mp3=False, cache_dir=cache,
                      redo=kb._parse_redo("2,1:4"), log=lambda *_: None)
    assert calls[4:] == [ch.paragraphs[0].sentences[1].spoken, ch.paragraphs[1].sentences[1].spoken]


def test_music_ducks_under_voice(tmp_path):
    sr = 16000
    music = (0.5 * np.sin(2 * np.pi * 220 * np.arange(sr * 2) / sr)).astype(np.float32)
    sf.write(str(tmp_path / "nhac.wav"), music, sr)
    voice = np.zeros(sr * 6, dtype=np.float32)
    voice[sr * 2: sr * 4] = 0.3 * np.sin(2 * np.pi * 150 * np.arange(sr * 2) / sr)
    mixed = kb.mix_music(voice, sr, str(tmp_path / "nhac.wav"), music_db=-20, duck_db=-12, fade_in=0, fade_out=0)
    quiet = mixed[int(sr * 1.0): int(sr * 1.8)]           # chỉ có nhạc
    under = (mixed - voice * 0)[int(sr * 2.8): int(sr * 3.6)] - voice[int(sr * 2.8): int(sr * 3.6)] * (mixed.max() and 1)
    rms = lambda a: float(np.sqrt(np.mean(a ** 2)))
    assert rms(quiet) > 2.5 * rms(under)                    # nhạc nhỏ hẳn khi có giọng
    assert abs(len(mixed) - len(voice)) == 0
