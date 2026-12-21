"""Build Kalender Beasiswa S2 (bagian dari aplikasi Belajar Mandarin).

Input : kalender/data/events.json, kalender/template.html
Output: public/kalender/index.html               (disajikan server.py di /kalender/, dengan link Beranda & .ics)
        public/kalender/kalender-beasiswa-s2.ics (semua tanggal, pengingat H-7 untuk tes & tenggat)
        kalender/dist/kalender-standalone.html   (satu file tanpa server; untuk artifact Claude)

Jalankan dari akar repo: python kalender/build.py
"""
import datetime as dt
import json
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "public" / "kalender"
CAT = {"lang": "Mandarin", "prep": "Persiapan", "cn": "Tiongkok", "hk": "Hong Kong", "tw": "Taiwan"}
LBL = {"test": "Tes", "reg": "Batas daftar", "task": "Target", "deadline": "Deadline", "info": "Info"}
FOOT_ANCHOR = "Dibuat 4 Desember 2026.</p>\n"
ICS_LINK = (
    '<p class="foot" style="margin-top:12px"><a class="lk" href="/kalender/kalender-beasiswa-s2.ics" download>'
    "Unduh semua tanggal (.ics)</a> untuk Google Calendar, Outlook atau Apple Calendar.</p>\n"
)
HEADER_ANCHOR = '<header class="band">'
HOME_LINK = (
    '<nav class="band" style="padding-bottom:0"><div class="wrap">'
    '<a href="/" style="color:var(--mut);text-decoration:none;font-size:15px">← Beranda</a> '
    '<a href="/catat/" style="float:right;color:var(--mut);text-decoration:none;font-size:15px">✎ Catat belajar</a>'
    '</div></nav>\n'
)


def ics_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def build_ics(events) -> str:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Kalender Beasiswa S2//ID",
           "CALSCALE:GREGORIAN", "X-WR-CALNAME:Beasiswa S2 2027-2028"]

    def add(uid, day, summary, desc, alarm):
        out.extend([
            "BEGIN:VEVENT", f"UID:{uid}@kalender-beasiswa-s2", f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
            f"DTEND;VALUE=DATE:{day + dt.timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{ics_escape(summary)}", f"DESCRIPTION:{ics_escape(desc)}", "TRANSP:TRANSPARENT",
        ])
        if alarm:
            out.extend(["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{ics_escape(summary)}",
                        "TRIGGER:-P7D", "END:VALARM"])
        out.append("END:VEVENT")

    for e in events:
        tag = f"[{CAT[e['c']]}] "
        desc = e["n"]
        if e.get("est"):
            desc += " (Tanggal perkiraan dari siklus sebelumnya — cek ulang.)"
        if e.get("u"):
            desc += "\n" + e["u"]
        start = dt.date.fromisoformat(e["s"])
        if e["k"] == "window":
            add(e["id"] + "-open", start, tag + "Buka: " + e["t"], desc, False)
            add(e["id"] + "-close", dt.date.fromisoformat(e["e"]), tag + "Tutup: " + e["t"], desc, True)
        else:
            add(e["id"], start, tag + LBL[e["k"]] + ": " + e["t"], desc,
                e["k"] in ("test", "reg", "deadline") and not e.get("done"))
    out.append("END:VCALENDAR")
    return "\r\n".join(out) + "\r\n"


def main():
    events = json.loads((HERE / "data/events.json").read_text(encoding="utf-8"))
    template = (HERE / "template.html").read_text(encoding="utf-8")
    page = template.replace("__EVENTS__", json.dumps(events, ensure_ascii=False))
    assert FOOT_ANCHOR in page, "footer anchor not found in template"
    assert HEADER_ANCHOR in page, "header anchor not found in template"

    (HERE / "dist").mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (HERE / "dist/kalender-standalone.html").write_text(page, encoding="utf-8")
    served = page.replace(FOOT_ANCHOR, FOOT_ANCHOR + ICS_LINK, 1).replace(HEADER_ANCHOR, HOME_LINK + HEADER_ANCHOR, 1)
    (OUT / "index.html").write_text(served, encoding="utf-8")
    (OUT / "kalender-beasiswa-s2.ics").write_text(build_ics(events), encoding="utf-8", newline="")
    print(f"{len(events)} events -> public/kalender/index.html, public/kalender/kalender-beasiswa-s2.ics, "
          "kalender/dist/kalender-standalone.html")


if __name__ == "__main__":
    main()
