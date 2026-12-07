import os


def detect_line_ending(path):
    """Detect the predominant line ending in an existing file."""
    if not os.path.isfile(path):
        return "\n"

    with open(path, "rb") as ifobj:
        data = ifobj.read()

    crlf_count = data.count(b"\r\n")
    lf_count = data.count(b"\n") - crlf_count
    cr_count = data.count(b"\r") - crlf_count
    counts = {"\r\n": crlf_count, "\n": lf_count, "\r": cr_count}
    line_ending = max(counts, key=counts.get)
    return line_ending if counts[line_ending] > 0 else "\n"


def write_text_preserving_line_endings(path, text, encoding="utf-8"):
    """Write text using the line-ending style of the existing file."""
    line_ending = detect_line_ending(path)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    text = normalized if line_ending == "\n" else normalized.replace("\n", line_ending)

    with open(path, "w", encoding=encoding, newline="") as ofobj:
        ofobj.write(text)
