"""강의용 합성 설문 PDF에서 확인한 사실만 반환한다. 개발자용 선택 실습."""
import argparse
import json
import re
from pathlib import Path

from pypdf import PdfReader


def read_survey(path, limit=2):
    trace = {"source": path.name, "pages_read": [], "facts": {}, "missing": []}
    try:
        pdf = PdfReader(path)
        trace["page_count"] = len(pdf.pages)
        for i, field in enumerate(("Invitations", "Responses"), 1):
            if i > limit or i > len(pdf.pages):
                break
            text = pdf.pages[i-1].extract_text() or ""
            trace["pages_read"].append(i)
            matches = re.findall(rf"^{field}: ([0-9]+)$", text, re.M)
            if len(matches) == 1:
                trace["facts"][field] = {"value": int(matches[0]), "page": i}
    except Exception as error:
        trace["error"] = type(error).__name__
    facts = trace["facts"]
    trace["missing"] = [key for key in ("Invitations", "Responses") if key not in facts]
    if not trace["missing"] and 0 <= facts["Responses"]["value"] <= facts["Invitations"]["value"] > 0:
        trace["rate_pct"] = round(facts["Responses"]["value"] / facts["Invitations"]["value"] * 100, 1)
    else:
        trace["rate_pct"] = None
    return trace


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--pages", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    print(json.dumps(read_survey(args.pdf, args.pages), ensure_ascii=False))
