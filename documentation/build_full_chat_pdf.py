# -*- coding: utf-8 -*-
"""Render every retrieved user/assistant message, without rewriting the dialogue."""
import hashlib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import build_chat_verbatim_pdf as chat
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Image, Paragraph, Spacer

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "full_chat_history.json"
OUTPUT = ROOT / "tcp_echo_full_conversation_el.pdf"
DRAFT = ROOT / "tcp_echo_full_conversation_layout.pdf"
ATTACH = Path(r"C:\Users\plevri\.t3\userdata\attachments")
PREFIX = "c48491f1-1251-4299-bc77-0a9f2afe6ad1-"
IMAGE_FILES = {
    "image_d2e6fd1f-a788-4a59-a50b-97dfd41418c5": "58bf1be5-af76-44be-8e6b-c31fe2618b64",
    "image_e76aa8a9-8c69-49c2-b770-bc34ec2f8130": "15488fe4-4741-47ca-8a90-ee443d7c2e74",
    "image_56715bbf-87ef-4733-84a7-081887d91a62": "81cbcfe4-84c6-49b1-bebe-260c1f1886cb",
    "image_bcf5fda4-b60d-450f-8413-ea0774224c22": "df66c9a9-4f41-4487-8088-0929c6758745",
    "image_62109979-54e0-412a-bbf0-d513109d756f": "42229b16-3a4b-45c3-aac4-087ff62fa395",
    "image_6e8e0c92-92da-4c97-b44e-93ddf33d2fe7": "88edf3da-fcea-4ac0-b4a0-40b1c1c6400a",
}
EXTRA_IMAGES = {
    6: "bca0a6ef-5530-4114-87de-26f1fd8b6259",
    103: "d8f3d0ed-108a-42ab-8dea-1f15d9c58e22",
}
ROLE = ParagraphStyle("Speaker", parent=chat.BODY, fontName="ChatBold", fontSize=10.4,
                      textColor=colors.HexColor("#18758A"), spaceBefore=19,
                      spaceAfter=8, keepWithNext=True)
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\((t3-context://v1/image/[^)]+)\)")


class FullRenderer(chat.Renderer):
    def __init__(self):
        super().__init__()
        self.images = []
        self.message_manifest = []

    def image(self, suffix):
        path = ATTACH / (PREFIX + suffix + ".png")
        if not path.is_file():
            raise FileNotFoundError(path)
        image = Image(str(path))
        factor = min(chat.WIDTH/image.imageWidth, 410/image.imageHeight, 1)
        image.drawWidth = image.imageWidth * factor
        image.drawHeight = image.imageHeight * factor
        image.hAlign = "LEFT"
        image.spaceBefore = 6
        image.spaceAfter = 13
        self.story.append(image)
        self.images.append(path)

    def message(self, item):
        self.message_role = "user" if item["createdBy"] == "user" else "assistant"
        label = "Εσύ" if self.message_role == "user" else "Βοηθός"
        stamp = datetime.fromisoformat(item["updatedAt"].replace("Z", "+00:00")) + timedelta(hours=2)
        self.story.append(Paragraph(label + " · " + stamp.strftime("%d/%m/%Y %H:%M"), ROLE))
        start = len(self.units)
        source = item["text"] or ""
        cursor = 0
        for match in IMAGE_RE.finditer(source):
            if source[cursor:match.start()].strip():
                self.render(source[cursor:match.start()])
            reference = match.group(2).rsplit("/", 1)[-1]
            self.image(IMAGE_FILES[reference])
            cursor = match.end()
        if source[cursor:].strip():
            self.render(source[cursor:])
        if item["position"] in EXTRA_IMAGES:
            self.image(EXTRA_IMAGES[item["position"]])
        self.message_manifest.append({
            "position": item["position"], "item_id": item["itemId"],
            "role": self.message_role, "source_chars": len(source),
            "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "first_unit": start, "last_unit_exclusive": len(self.units),
        })
        self.story.append(Spacer(1, 6))


def build():
    original = SOURCE.read_bytes()
    history = json.loads(original.decode("utf-8"))
    # Include the entire conversation up to the user's correction requesting it.
    # The current turn's in-progress commentary is outside that completed snapshot.
    messages = [m for m in history["items"] if m["position"] <= 404
                and m["type"] in ("user_message", "assistant_message")]
    if any(m["textTruncated"] for m in messages):
        raise ValueError("An incomplete message was retrieved")
    if len({m["itemId"] for m in messages}) != len(messages):
        raise ValueError("Duplicate messages")
    if [m["position"] for m in messages] != sorted(m["position"] for m in messages):
        raise ValueError("Messages out of order")
    renderer = FullRenderer()
    for item in messages:
        renderer.message(item)
    chat.ChatDoc(DRAFT).build(renderer.story)
    reader = PdfReader(str(DRAFT))
    extracted, misses = chat.validate(reader, renderer.units)
    writer = PdfWriter()
    writer.append(reader)
    writer.add_attachment("full_chat_history.json", original)
    for image_path in dict.fromkeys(renderer.images):
        writer.add_attachment(image_path.name, image_path.read_bytes())
    writer.add_metadata({"/Title": "Ολόκληρη η συνομιλία — Vitis και TCP Echo Server",
                         "/Author": "Εξαγωγή πλήρους ιστορικού συνομιλίας",
                         "/Subject": "Όλα τα μηνύματα χρήστη και βοηθού με τη χρονική τους σειρά"})
    with OUTPUT.open("wb") as stream:
        writer.write(stream)
    (ROOT/"full_chat_extracted.txt").write_text(extracted, encoding="utf-8")
    (ROOT/"full_chat_expected.json").write_text(json.dumps(renderer.units, ensure_ascii=False,
                                                          indent=2), encoding="utf-8")
    report = {"messages": len(messages),
              "user_messages": sum(m["createdBy"]=="user" for m in messages),
              "assistant_messages": sum(m["createdBy"]=="agent" for m in messages),
              "first_position": messages[0]["position"], "last_position": messages[-1]["position"],
              "pages": len(reader.pages), "code_boxes": renderer.code_count,
              "tables": renderer.table_count, "decoded_quotes": renderer.quote_count,
              "images": len(renderer.images), "ordered_content_units": len(renderer.units),
              "ordered_text_mismatches": misses, "message_manifest": renderer.message_manifest,
              "embedded_source_sha256": hashlib.sha256(original).hexdigest(),
              "pdf_bytes": OUTPUT.stat().st_size}
    (ROOT/"full_chat_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                               encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k not in ("message_manifest", "ordered_text_mismatches")},
                     ensure_ascii=True, indent=2))
    print("Ordered text mismatches:", len(misses))
    if misses:
        print(json.dumps(misses[:15], ensure_ascii=True, indent=2))
        raise SystemExit(1)


if __name__ == "__main__":
    build()
