"""Build the quiz artifact page for a digital spec.

    python build_quiz.py specs/<name>.json

Writes out/<prefix>-quiz.html with every item's questions, answers and reasons,
plus any fixed post-test sets ("post_bank" / "post_banks") and the text of the item's wiki page
(for Claude to write post-test questions from). Publish it with the Artifact tool, capabilities {db: {}, sample: {}}.

Output goes to an out/ folder next to the spec (gitignored: the page embeds the
answers). Wiki paths resolve as in build_dashboard.py.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_dashboard import wiki_dir, post_banks

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE_CHARS = 7000

def rd(p):
    with open(p, encoding="utf-8") as f: return f.read()

def page_text(path):
    s = rd(path)
    s = re.sub(r"^---\n.*?\n---\n", "", s, count=1, flags=re.S)
    # Link lists, wherever they sit on the page; everything else is kept.
    s = re.sub(r"^## (?:Related|Sources|Linked from)[ \t]*\n.*?(?=^## |\Z)", "", s, flags=re.S | re.M)
    s = re.sub(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]", lambda m: m.group(2) or m.group(1).replace("-", " "), s)
    return s.strip()[:PAGE_CHARS]

def check_keys(item_id, qs, where):
    """The page marks a choice right when it equals the key: "A"-"D" for mc, "True"/"False" for tf.
    A tf keyed as a letter can never match, so every answer to it is marked wrong."""
    for k, q in enumerate(qs, 1):
        ok = q["answer"] in ("True", "False") if q["type"] == "tf" else q["answer"] in "ABCDE"[:len(q.get("options") or [])]
        assert ok, f"{item_id} {where} Q{k}: answer {q['answer']!r} is not a valid {q['type']} key"

MAX_LETTER_SHARE = 0.4   # no answer letter may key more than this share of a set's mc questions
MIN_MC_FOR_BALANCE = 20  # below this many mc questions, chance alone can skew the letters

def check_balance(label, qs):
    """Writers tend to put the right option second, and then guessing "B" scores well. Spread the
    keys by shuffling each question's options with a seed (e.g. its stem) in the spec generator,
    so rebuilds keep the same letters, and remap any saved attempts' choices once."""
    keys = [q["answer"] for q in qs if q["type"] == "mc"]
    if len(keys) < MIN_MC_FOR_BALANCE: return
    top = max("ABCDE", key=keys.count)
    share = keys.count(top) / len(keys)
    assert share <= MAX_LETTER_SHARE, (f"{label}: {keys.count(top)} of {len(keys)} mc answers are {top} "
        f"({share:.0%}, limit {MAX_LETTER_SHARE:.0%}). Shuffle the options (seeded) in the spec and remap saved attempts.")

def main(spec_path):
    S = json.loads(rd(spec_path)); C = S["course"]; W, _ = wiki_dir(C, spec_path)
    items = []
    for i in S["items"]:
        assert i["format"] == "mcq", f"{i['id']}: the digital quiz takes mcq items only"
        check_keys(i["id"], i["questions"], "pre-test")
        for b in post_banks(i): check_keys(i["id"], b["questions"], b.get("label", "post-test"))
        items.append(dict(id=i["id"], title=i["title"], col=i["col"], lec=i["lec"], mins=i["mins"], due=i["due"],
                          logic=i["logic"], needs=i.get("needs", []), questions=i["questions"], post_banks=post_banks(i),
                          page=page_text(os.path.join(W, i["id"] + ".md"))))
    check_balance("pre-test", [q for i in S["items"] for q in i["questions"]])
    check_balance("post-test sets", [q for i in S["items"] for b in post_banks(i) for q in b["questions"]])
    data = dict(course=dict(prefix=C["prefix"], title=C["title"], eyebrow=C["quiz"]["eyebrow"], heading=C["quiz"]["heading"],
                            subject=C["quiz"]["subject"], exam=C["exam"], cols=C["cols"], notes=bool(C.get("notes")), mcq_only=bool(C.get("mcq_only")), mock=C.get("mock"), mock_version=C.get("mock_version", 1),
                            **{"pass": C.get("pass", 0.8), "solid": C.get("solid", 0.9)}), items=items)
    html = rd(os.path.join(HERE, "quiz_template.html"))
    html = html.replace("@@PAGE_TITLE@@", C["quiz"]["page_title"])
    html = html.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    out_dir = os.path.join(os.path.dirname(os.path.abspath(spec_path)), "out")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, C["prefix"] + "-quiz.html")
    with open(out, "w", encoding="utf-8") as f: f.write(html)
    print("wrote", out, len(html), "bytes,", len(items), "items")

if __name__ == "__main__":
    main(sys.argv[1])
