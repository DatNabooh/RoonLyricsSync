from core.providers import extract_genius_lyrics


def test_genius_extraction_handles_breaks_links_and_excluded_headers():
    html = """
    <html><body>
      <div data-lyrics-container="true">
        <div data-exclude-from-selection="true"><span>12 Contributors</span>Song Lyrics</div>
        [Verse 1]<br>First <a href="#"><span>line</span></a><br/>Second &amp; line
      </div>
      <div class="other">Not lyrics</div>
      <div data-lyrics-container="true">[Chorus]<br>La <i>la</i></div>
    </body></html>
    """
    text = extract_genius_lyrics(html)
    lines = [line.strip() for line in text.split("\n")]
    assert "12 Contributors" not in text
    assert "Not lyrics" not in text
    assert lines == ["[Verse 1]", "First line", "Second & line", "[Chorus]", "La la"]
