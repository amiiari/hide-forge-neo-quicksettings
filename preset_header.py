"""Switching the UI Preset swaps the prompt's header (the default prompt's lines before its first
blank line: LoRA, artist, quality tags) and keeps the rest of the prompt, like the Krita fork's
styles do. No Forge imports, so `python preset_header.py` runs its check."""
import re


def header(template):
    """A default prompt's lines before its first blank line."""
    out = []
    for line in (template or "").strip("\n").split("\n"):
        if not line.strip():
            break
        out.append(line)
    return "\n".join(out)


def _key(line):
    """A header line compared without its LoRA strengths, spacing and trailing comma."""
    line = re.sub(r"(<lora:[^:<>]+):[^<>]*>", r"\1>", line, flags=re.I)
    return " ".join(line.lower().split()).rstrip(", ")


def swap(prompt, new_template, templates):
    """The prompt after switching to the preset whose default prompt is `new_template`.
    Empty, or still exactly one of the presets' default prompts: the new default prompt whole.
    Otherwise its header lines (any preset's, LoRA strengths aside) become the new preset's, the
    rest as it was; a header that already is the new one stays as written (your edited strength).
    ponytail: only lines matching a preset's header line exactly (strengths aside) count; a header
    line you added tags to isn't recognised and the new header goes above it."""
    if not prompt.strip() or prompt.strip() in {t.strip() for t in templates if t}:
        return new_template
    known = {_key(l) for t in templates for l in header(t).split("\n") if l.strip()}
    new = header(new_template).split("\n") if header(new_template) else []
    lines = prompt.split("\n")
    n = 0
    while n < len(lines) and lines[n].strip() and _key(lines[n]) in known:
        n += 1
    if [_key(l) for l in lines[:n]] == [_key(l) for l in new]:
        return prompt
    rest = lines[n:]
    if not new:
        return "\n".join(rest).lstrip("\n")
    if not n and rest and rest[0].strip():
        rest = [""] + rest                    # her layout: a blank line under the header
    return "\n".join(new + rest)


if __name__ == "__main__":
    sd = "<lora:amiiari-anima-v5.3:0.95>, @amiiari,\nmasterpiece, best quality, score_9,\n\n__angles__,\nSUBJECT,"
    xl = "<lora:amiiari_illustrious_v11:1>,\n(masterpiece, best quality:1.2), absurdres, \n\n__angles__, \nCLOTHES,"
    both = [sd, xl]
    body = "\n\nfrom above,\n1futa, solo,"
    anima_head, illu_head = header(sd), header(xl)
    assert illu_head == "<lora:amiiari_illustrious_v11:1>,\n(masterpiece, best quality:1.2), absurdres, "
    # her prompt keeps everything under the header
    assert swap(anima_head + body, xl, both) == illu_head + body
    edited = illu_head.replace(":1>", ":0.6>")
    assert swap(edited + body, sd, both) == anima_head + body                  # strength she edited: still found
    assert swap(edited + body, xl, both) == edited + body                      # same preset again: her 0.6 stays
    # an empty box or an untouched template gets the whole new template, as before
    assert swap("", xl, both) == xl and swap(sd, xl, both) == xl
    assert swap("1girl, cafe", xl, both) == illu_head + "\n\n1girl, cafe"      # no header yet: goes on top
    assert swap(anima_head + body, "1girl", both) == "1girl" + body            # a one-block template: all header
    print("preset_header: ok")
