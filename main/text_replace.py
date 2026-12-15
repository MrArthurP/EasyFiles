"""Find-and-replace inside a paragraph, shared by the Word and PowerPoint operations."""


def replace_in_paragraph(paragraph, find: str, replace: str) -> int:
    """Replace ``find`` in a python-docx or python-pptx paragraph and return how many were replaced.

    Formatting is kept when the text sits inside a single run. If it is split across runs,
    the paragraph text is merged into its first run (the first run's formatting wins).
    """
    runs = list(paragraph.runs)
    count = 0
    for run in runs:
        found = run.text.count(find)
        if found:
            run.text = run.text.replace(find, replace)
            count += found
    if count or not runs:
        return count

    text = "".join(run.text for run in runs)
    count = text.count(find)
    if count:
        runs[0].text = text.replace(find, replace)
        for run in runs[1:]:
            run.text = ""
    return count
