import docx
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = docx.Document(r'C:\Users\VIKRAM\.gemini\antigravity\brain\593189cf-e1e3-4dfd-b301-306471a86ca1\.user_uploaded\media_1795846330669_8c1ed01a.docx')

print('=== CORE PROPERTIES ===')
cp = doc.core_properties
print('Title:', cp.title)
print('Author:', cp.author)

print('\n=== SECTIONS ===')
for i, s in enumerate(doc.sections):
    print(f'Section {i}: LM={s.left_margin.inches:.2f}" RM={s.right_margin.inches:.2f}" TM={s.top_margin.inches:.2f}" BM={s.bottom_margin.inches:.2f}" PageW={s.page_width.inches:.2f}" PageH={s.page_height.inches:.2f}"')

print('\n=== STYLES USED ===')
styles_used = set()
for p in doc.paragraphs:
    styles_used.add(p.style.name)
print(sorted(styles_used))

print('\n=== ALL PARAGRAPHS ===')
for i, p in enumerate(doc.paragraphs[:120]):
    runs_info = []
    for r in p.runs:
        bold = r.bold
        italic = r.italic
        size = r.font.size.pt if r.font.size else None
        color = r.font.color.rgb if r.font.color and r.font.color.type else None
        runs_info.append(f"bold={bold},size={size},color={color}")
    print(f'[{i}] Style={p.style.name!r} Align={p.alignment} Runs=[{" | ".join(runs_info[:3])}] | TEXT: {p.text[:120]}')

print('\n=== TABLES ===')
for ti, t in enumerate(doc.tables):
    print(f'Table {ti}: {len(t.rows)} rows x {len(t.columns)} cols')
    for ri, row in enumerate(t.rows[:3]):
        for ci, cell in enumerate(row.cells):
            print(f'  [{ri}][{ci}]: {cell.text[:60]!r}')
