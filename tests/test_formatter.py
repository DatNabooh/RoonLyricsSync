from core.formatter import (
    classify,
    clean_for_roon,
    clean_plain,
    clean_title,
    is_instrumental_text,
    is_synced,
    looks_instrumental,
    primary_artist,
)
from core.models import LyricsKind


def test_three_decimals_are_truncated():
    assert clean_for_roon("[01:23.456]Hello") == "[01:23.45] Hello"


def test_missing_or_short_fraction_is_padded():
    assert clean_for_roon("[01:23]Hi") == "[01:23.00] Hi"
    assert clean_for_roon("[1:2.3]x") == "[01:02.30] x"


def test_word_level_tags_are_removed():
    text = "[00:10.00]<00:10.00>Hello <00:10.50>world <00:11.204>again"
    assert clean_for_roon(text) == "[00:10.00] Hello world again"


def test_headers_are_removed():
    text = "[ar:Artist]\n[ti:Title]\n[al:Album]\n[by:me]\n[length: 03:20]\n[re:tool]\n[ve:1.0]\n[00:01.00]A"
    assert clean_for_roon(text) == "[00:01.00] A"


def test_multi_timestamps_are_split_and_sorted():
    text = "[00:30.00]B\n[00:10.00][00:50.00]A"
    assert clean_for_roon(text) == "[00:10.00] A\n[00:30.00] B\n[00:50.00] A"


def test_offset_is_applied():
    assert clean_for_roon("[offset:+500]\n[00:10.00]A") == "[00:09.50] A"
    assert clean_for_roon("[offset:-250]\n[00:10.00]A") == "[00:10.25] A"


def test_empty_timestamped_lines_are_kept_and_untimed_lines_dropped():
    text = "﻿Intro text\r\n[00:05.00]\r\n[00:06.10]  Line   one "
    assert clean_for_roon(text) == "[00:05.00]\n[00:06.10] Line one"


def test_detection():
    assert is_synced("[00:12.34] a")
    assert is_synced("[00:12.345] a")
    assert not is_synced("just words")
    assert classify("") == LyricsKind.NONE
    assert classify("  \n ") == LyricsKind.NONE
    assert classify("[00:12.34] a") == LyricsKind.SYNCED
    assert classify("words") == LyricsKind.PLAIN


def test_clean_plain_keeps_section_headers():
    text = "[ar:Someone]\r\n[Chorus: Artist]\r\nLa la\r\n\r\n\r\n\r\nEnd  "
    assert clean_plain(text) == "[Chorus: Artist]\nLa la\n\nEnd"


def test_clean_plain_strips_timestamps():
    assert clean_plain("[00:01.00] Hello\n[00:02.00]World") == "Hello\nWorld"


def test_instrumental_detection():
    assert looks_instrumental("Song (Instrumental)")
    assert looks_instrumental("Song [Inst.]")
    assert looks_instrumental("Morceau (Instru)")
    assert looks_instrumental("", "Instrumental Version")
    assert not looks_instrumental("Instinct")
    assert not looks_instrumental("Institution")
    assert is_instrumental_text("[Instrumental]")
    assert not is_instrumental_text("This song is about an instrumental break and more words")


def test_title_and_artist_cleanup():
    assert clean_title("Song (Remastered 2011)") == "Song"
    assert clean_title("Song - 2011 Remaster") == "Song"
    assert clean_title("Song feat. Other") == "Song"
    assert clean_title("(Untitled)") == "(Untitled)"
    assert primary_artist("Artist feat. Guest") == "Artist"
    assert primary_artist("A; B") == "A"
    assert primary_artist("Simon & Garfunkel") == "Simon & Garfunkel"
