"""
Build PhisGuard Synopsis DOCX — matching Project_Synopsis_diya.docx formatting exactly.
Candidate: Sonu Kumar | Roll No: 2301301142
"""

from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import copy, os

REF_PATH = r'C:\Users\VIKRAM\.gemini\antigravity\brain\593189cf-e1e3-4dfd-b301-306471a86ca1\.user_uploaded\media_1795846330669_8c1ed01a.docx'
OUT_PATH = r's:\Phisgaurd Project\reports\PhisGuard_Synopsis_SonuKumar.docx'
FIG_DIR  = r's:\Phisgaurd Project\reports\figures'

# ─── Open the reference doc to inherit styles ───────────────────────────────
ref = Document(REF_PATH)
doc = Document(REF_PATH)   # start from ref so all styles are inherited

# Remove every existing paragraph and table (we'll rewrite content)
for element in list(doc.element.body):
    doc.element.body.remove(element)

# ─── Helper functions ────────────────────────────────────────────────────────

def add_para(style='Normal', text='', align=None, bold=None, size=None,
             color=None, space_after=None, space_before=None):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    if space_before is not None:
        p.paragraph_format.space_before = Pt(space_before)
    if text:
        run = p.add_run(text)
        if bold is not None:
            run.bold = bold
        if size is not None:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = RGBColor(*color)
    return p

def add_body(text, justify=True):
    p = doc.add_paragraph(style='Body Text')
    if justify:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.add_run(text)
    return p

def add_bullet(text):
    p = doc.add_paragraph(style='List Paragraph')
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = p.add_run(text)
    run.font.size = Pt(12)
    return p

def add_h1(text):
    return doc.add_heading(text, level=1)

def add_h2(number, text):
    p = doc.add_paragraph(style='Heading 2')
    p.add_run(f'{number}.\t{text}')
    return p

def add_h3(text):
    return doc.add_paragraph(text, style='Heading 3')

def add_fig_caption(text):
    p = doc.add_paragraph(style='Normal')
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(text)
    return p

def add_table_caption(text):
    p = doc.add_paragraph(style='Normal')
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(text)
    return p

def shade_cell(cell, fill_hex):
    """Light blue shade for header cells."""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill_hex)
    tcPr.append(shd)

def apply_table_borders(table):
    """Apply black single-line borders matching the reference table style."""
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    tbl = table._tbl
    tblPr = tbl.find(qn('w:tblPr'))
    if tblPr is None:
        tblPr = OxmlElement('w:tblPr')
        tbl.insert(0, tblPr)
    # Remove existing borders element if present
    existing = tblPr.find(qn('w:tblBorders'))
    if existing is not None:
        tblPr.remove(existing)
    tblBorders = OxmlElement('w:tblBorders')
    for tag in ('top','left','bottom','right','insideH','insideV'):
        el = OxmlElement(f'w:{tag}')
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), '4')
        el.set(qn('w:space'), '0')
        el.set(qn('w:color'), '000000')
        tblBorders.append(el)
    tblPr.append(tblBorders)

def style_header_row(table, fill='BDD7EE'):
    apply_table_borders(table)
    for cell in table.rows[0].cells:
        shade_cell(cell, fill)
        for p in cell.paragraphs:
            for run in p.runs:
                run.bold = True

def add_image_placeholder(fig_path, caption):
    """Insert actual image if present, else insert a placeholder caption."""
    if os.path.exists(fig_path):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(fig_path, width=Inches(5.5))
    else:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(f'[{caption} — image file not found]')
        run.font.italic = True
    add_fig_caption(caption)
    doc.add_paragraph(style='Body Text')   # spacer

def set_col_widths(table, widths_in_inches):
    for row in table.rows:
        for i, cell in enumerate(row.cells):
            cell.width = Inches(widths_in_inches[i])

# ─── SECTION 0: Page Setup ───────────────────────────────────────────────────
# Section 0 (cover page) — same margins as ref: LM 1.0" RM 0.75" TM 0.74" BM 0.19"
section0 = doc.sections[0] if doc.sections else doc.add_section()
section0.left_margin   = Inches(1.0)
section0.right_margin  = Inches(0.75)
section0.top_margin    = Inches(0.74)
section0.bottom_margin = Inches(0.19)

# ─── COVER PAGE ──────────────────────────────────────────────────────────────
p_title = doc.add_paragraph(style='Title')
p_title.add_run('PhisGuard – AI-Powered Phishing Email Detection & Real-Time Threat Analysis Platform')

add_para('Normal', 'A PROJECT SYNOPSIS', WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=15.5)
add_para('Normal', 'Submitted in partial fulfillment of the requirements for the award of the degree', WD_ALIGN_PARAGRAPH.CENTER, size=14)
add_para('Heading 2', 'of', WD_ALIGN_PARAGRAPH.CENTER)
add_para('Heading 3', 'BACHELOR OF TECHNOLOGY', WD_ALIGN_PARAGRAPH.CENTER)
add_para('Normal', 'in', WD_ALIGN_PARAGRAPH.CENTER, size=14)
add_para('Heading 3', 'COMPUTER SCIENCE AND ENGINEERING', WD_ALIGN_PARAGRAPH.CENTER)
add_para('Normal', 'Specialization in', WD_ALIGN_PARAGRAPH.CENTER, size=11.5)
add_para('Heading 3', 'CYBER SECURITY / AIML', WD_ALIGN_PARAGRAPH.CENTER)
add_para('Normal', 'Submitted By :', WD_ALIGN_PARAGRAPH.CENTER, size=14)
add_para('Normal', 'Sonu Kumar (2301301142)', WD_ALIGN_PARAGRAPH.CENTER, size=12)
doc.add_paragraph(style='Body Text')
add_para('Normal', 'Under the Supervision of', WD_ALIGN_PARAGRAPH.CENTER, size=14)
add_para('Heading 2', 'Dr. Rajesh Kumar', WD_ALIGN_PARAGRAPH.CENTER)
add_para('Normal', '(Faculty Mentor, School of Computer Science & Engineering)', WD_ALIGN_PARAGRAPH.CENTER, size=11.5)
doc.add_paragraph(style='Body Text')
doc.add_paragraph(style='Body Text')
add_para('Normal', 'SCHOOL OF COMPUTER SCIENCE & ENGINEERING', WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=18)
doc.add_paragraph(style='Body Text')
p_univ = doc.add_paragraph(style='Normal')
p_univ.alignment = WD_ALIGN_PARAGRAPH.CENTER
run_u = p_univ.add_run('GEETA UNIVERSITY, PANIPAT')
run_u.bold = True
run_u.font.size = Pt(20)
run_u.font.color.rgb = RGBColor(0x1F, 0x38, 0x63)
doc.add_paragraph(style='Body Text')
add_para('Heading 2', 'Dec 2026', WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph(style='Body Text')

# ─── PAGE BREAK + change section margins for body ────────────────────────────
doc.add_page_break()
new_sec = doc.add_section()
new_sec.left_margin   = Inches(1.0)
new_sec.right_margin  = Inches(0.75)
new_sec.top_margin    = Inches(0.96)
new_sec.bottom_margin = Inches(0.69)

# ─── ABSTRACT ────────────────────────────────────────────────────────────────
add_h1('Abstract')
doc.add_paragraph(style='Body Text')
add_body(
    'PhisGuard – AI-Powered Phishing Email Detection & Real-Time Threat Analysis Platform is a '
    'machine-learning-driven cybersecurity system designed to detect and neutralise phishing '
    'threats in real time. Phishing emails remain the leading vector of cyber-attacks, responsible '
    'for more than 90% of organisational data breaches globally. Existing defences rely on static '
    'domain blacklists and keyword rules that are blind to zero-day URLs, typosquatted domains, and '
    'linguistically sophisticated deception.'
)
add_body(
    'PhisGuard addresses this gap through a multi-modal feature extraction engine that fuses '
    'natural language processing (TF-IDF with bigram vocabulary of 5,000 dimensions), sixteen '
    'handcrafted URL heuristics (entropy, subdomain depth, IP-embedded links), and cryptographic '
    'email-header verification (SPF, DKIM, DMARC). Five machine-learning classifiers—Multinomial '
    'Naive Bayes, Linear SVM, Logistic Regression, Random Forest, and Gradient Boosting—are '
    'trained on 18,650 labelled emails and fused via weighted soft-voting to form the PhisGuard '
    'Ensemble, which achieves 96.4% accuracy, 96.8% recall, and a ROC-AUC of 0.992 on a held-out '
    'test set of 3,730 emails.'
)
add_body(
    'An automated IMAP live-inbox monitor streams new messages to a glassmorphic web dashboard '
    'in real time using Server-Sent Events (SSE). The dashboard presents an SVG radial risk gauge, '
    'per-email explainability diagnostics, and a REST API for integration with existing security '
    'toolchains. A suite of 33 automated unit tests passes at 100%, confirming system reliability. '
    'The platform is built with Python 3, Flask, Scikit-learn, NLTK, and modern HTML5/CSS3/JS.'
)

# ─── TABLE OF CONTENTS ───────────────────────────────────────────────────────
add_h1('Table of Contents')
doc.add_paragraph(style='Body Text')

toc = doc.add_table(rows=18, cols=3)
toc.style = 'Normal Table'
toc.alignment = WD_TABLE_ALIGNMENT.CENTER
set_col_widths(toc, [0.6, 5.0, 1.0])
headers = ['S.No.', 'Section', 'Page No.']
for i, h in enumerate(headers):
    toc.rows[0].cells[i].text = h
style_header_row(toc)

sections_toc = [
    ('1','Introduction','1'),('2','Problem Statement','1'),('3','Objectives','2'),
    ('4','Scope of the Project','2'),('5','Literature Review and Existing Systems','2'),
    ('6','Proposed System','3'),('7','Methodology','3'),('8','System Architecture and Design','4'),
    ('9','Modules Description','4'),('10','Technologies and Requirements','5'),
    ('11','Implementation Status','5'),('12','Testing Summary','6'),
    ('13','Expected Outcomes and Applications','6'),('14','Limitations','7'),
    ('15','Future Scope','7'),('16','Conclusion','7'),('17','References','8'),
]
for i, (no, sec, pg) in enumerate(sections_toc):
    row = toc.rows[i+1]
    row.cells[0].text = no
    row.cells[1].text = sec
    row.cells[2].text = pg

# ─── SECTION 1: INTRODUCTION ─────────────────────────────────────────────────
add_h2('1', 'Introduction')
add_body(
    'Phishing is a form of social engineering in which an attacker impersonates a trusted entity—a '
    'bank, government agency, or colleague—to deceive a victim into disclosing credentials, '
    'financial information, or installing malware. The Anti-Phishing Working Group (APWG) reported '
    'more than 1.3 million unique phishing sites in the first half of 2023 alone, and the IBM '
    'Security Cost of a Data Breach Report 2023 found that phishing-initiated breaches cost '
    'organisations an average of USD 4.76 million each.'
)
add_body(
    'Traditional countermeasures—DNS-based block-lists, reputation engines, and static keyword '
    'filters—are reactive: they depend on prior knowledge of malicious domains and fail completely '
    'against zero-day attacks, homograph spoofing, and contextually convincing Business Email '
    'Compromise (BEC) messages. Modern machine-learning approaches improve detection but typically '
    'treat the email as a single text document, ignoring the rich signals available in the message '
    'envelope, URL structure, and authentication headers.'
)
add_body(
    'PhisGuard is designed to close this gap. It treats each email as a structured artefact with '
    'at least three independent evidence streams—natural language content, URL lexical features, '
    'and cryptographic authentication state—and fuses them through an ensemble of five classifiers '
    'to deliver robust, explainable risk assessments in real time.'
)

# ─── SECTION 2: PROBLEM STATEMENT ───────────────────────────────────────────
add_h2('2', 'Problem Statement')
add_body(
    'Despite decades of spam filtering research, phishing attacks continue to escalate in '
    'sophistication and volume. The core limitations of existing solutions are:'
)
add_bullet('Static block-lists become obsolete within hours of a campaign launch because attackers rotate domains continuously.')
add_bullet('Single-modality classifiers trained only on email body text miss URL-based attacks that carry little suspicious text.')
add_bullet('Rule-based heuristic engines generate high false-positive rates, reducing user trust and increasing alert fatigue.')
add_bullet('Commercial Secure Email Gateways (SEGs) are closed-source black boxes that provide no explanation, making it impossible for security teams to audit or refine decisions.')
add_bullet('No freely available, open-source platform integrates real-time IMAP monitoring, multi-modal ML classification, and transparent per-email AI diagnosis in a single deployable tool.')
add_body(
    'The problem addressed by this project is: how can an open-source, multi-modal machine-learning '
    'platform classify phishing emails with accuracy exceeding 96%, provide transparent risk '
    'explanations, and monitor live inboxes in real time—all without reliance on third-party '
    'reputation services or static blacklists?'
)

# ─── SECTION 3: OBJECTIVES ───────────────────────────────────────────────────
add_h2('3', 'Objectives')
add_bullet('To build a multi-modal feature extraction engine combining TF-IDF NLP text analysis (5,000 bigram features), sixteen URL structural heuristics, and SPF/DKIM/DMARC header verification.')
add_bullet('To implement and rigorously benchmark five machine-learning classifiers: Multinomial Naive Bayes, Linear SVM, Logistic Regression, Random Forest, and Gradient Boosting using 5-fold cross-validation.')
add_bullet('To design a weighted soft-voting ensemble that achieves accuracy ≥ 96% and ROC-AUC ≥ 0.99 on a held-out test set of 3,730 emails.')
add_bullet('To build an automated, non-destructive IMAP live-inbox monitor using permanent UID fetch (BODY.PEEK[]) and Server-Sent Events (SSE) for zero-latency threat alerts.')
add_bullet('To design an interactive glassmorphic web dashboard with SVG radial risk gauges, per-email explainability diagnostics, and a REST API endpoint (/api/analyze).')
add_bullet('To validate the system reliability through a suite of 33 automated unit tests covering preprocessing, feature extraction, classification, and live monitoring.')

# ─── SECTION 4: SCOPE ────────────────────────────────────────────────────────
add_h2('4', 'Scope of the Project')
add_h3('In scope')
add_bullet('Full MIME/RFC 822 email parsing: multipart decoding, HTML stripping, link extraction, and text normalisation.')
add_bullet('Multi-modal feature extraction: 5,000-dimensional TF-IDF bigram vectors combined with 16 URL heuristic flags and 3 SPF/DKIM/DMARC binary features.')
add_bullet('Training, evaluation, and serialisation of five ML classifiers and one weighted soft-voting ensemble.')
add_bullet('Real-time IMAP inbox monitoring over SSL/TLS (port 993) with duplicate-safe UID tracking and SSE event broadcasting.')
add_bullet('Interactive web dashboard: email paste-and-analyse interface, live stream monitor, radial gauge, AI diagnosis modal, and REST API.')
add_bullet('Comprehensive unit test suite (33 tests) and academic documentation including a 35-page project report and this synopsis.')

add_h3('Out of scope (current version)')
add_bullet('Deep-learning or transformer-based models (BERT, RoBERTa); integration is planned as future work.')
add_bullet('OCR-based extraction of text from embedded images or PDF attachments.')
add_bullet('Browser extension or mail-client plugin packaging.')
add_bullet('Multi-language email analysis beyond English.')
add_bullet('Large-scale cloud deployment and enterprise multi-tenant architecture.')

# ─── SECTION 5: LITERATURE REVIEW ───────────────────────────────────────────
add_h2('5', 'Literature Review and Existing Systems')
add_body(
    'Phishing detection research has progressed through several generations of approaches. '
    'Each generation addresses the shortcomings of its predecessor, but all leave residual gaps '
    'that PhisGuard is designed to fill.'
)
add_table_caption('Table 1: Comparison of Existing Approaches with PhisGuard')
doc.add_paragraph(style='Body Text')

t1 = doc.add_table(rows=5, cols=3)
t1.style = 'Normal Table'
t1.alignment = WD_TABLE_ALIGNMENT.CENTER
set_col_widths(t1, [1.6, 2.4, 2.65])
t1_data = [
    ('Approach', 'Typical limitation', 'How PhisGuard responds'),
    ('DNS block-lists (SURBL, DNSBL)',
     'Obsolete within hours; zero-day domains bypass entirely',
     'Lexical URL heuristics (entropy, subdomains, token randomness) require no prior domain knowledge'),
    ('Keyword and rule-based filters',
     'High false-positive rates; bypassed by synonym substitution',
     'N-gram TF-IDF semantic modelling across 5,000 vocabulary dimensions'),
    ('Single-model ML classifiers',
     'High variance on unseen attack surfaces; no ensemble diversity',
     'Weighted soft-voting across five diverse linear and non-linear classifiers'),
    ('Commercial SEGs (Proofpoint, Mimecast)',
     'Closed-source black box; no per-email explanation; high licensing cost',
     'Open-source; transparent AI diagnosis showing suspicious tokens, URL flags, and authentication state'),
]
for ri, row_data in enumerate(t1_data):
    for ci, val in enumerate(row_data):
        cell = t1.rows[ri].cells[ci]
        cell.text = val
style_header_row(t1)
doc.add_paragraph(style='Body Text')
add_body(
    'The technical foundation of the project draws on established work in email classification '
    '(Drucker et al., 1999; Abu-Nimeh et al., 2007), URL-based phishing detection (Ma et al., '
    '2009), ensemble methods (Breiman, 2001; Friedman, 2001), and email authentication standards '
    '(Kitterman, 2014; Crocker et al., 2011). The live-monitoring architecture is informed by '
    'IMAP IDLE RFC 2177 (Leiba, 1997) and SSE specification (W3C, 2015).'
)

# ─── SECTION 6: PROPOSED SYSTEM ─────────────────────────────────────────────
add_h2('6', 'Proposed System')
add_body(
    'PhisGuard is a deployable Python application with five tightly integrated subsystems that '
    'collectively transform a raw email message into a structured, explainable risk verdict in '
    'under 200 milliseconds. Its key capabilities are listed in Table 2.'
)
add_table_caption('Table 2: Key Features of the Proposed System')
doc.add_paragraph(style='Body Text')

t2 = doc.add_table(rows=6, cols=2)
t2.style = 'Normal Table'
t2.alignment = WD_TABLE_ALIGNMENT.CENTER
set_col_widths(t2, [2.2, 4.5])
t2_data = [
    ('Subsystem', 'Key features'),
    ('Email Preprocessing Engine',
     'RFC 822 / MIME multipart parsing; HTML tag stripping; URL extraction; lemmatisation and stop-word removal'),
    ('Multi-Modal Feature Extractor',
     '5,000-dimensional TF-IDF bigram vectors; 16 URL heuristic flags (entropy, subdomain depth, IP links, TLD risk); SPF / DKIM / DMARC binary flags'),
    ('Ensemble Classification Core',
     'Calibrated probability outputs from 5 classifiers fused via weighted soft-voting; overall Accuracy 96.4%, F1 0.964, ROC-AUC 0.992'),
    ('IMAP Live-Inbox Monitor',
     'Background daemon; SSL/TLS IMAP4 connection; permanent UID fetch (BODY.PEEK[]); Server-Sent Events broadcast; duplicate-safe message tracking'),
    ('Web Dashboard & REST API',
     'Glassmorphic HTML5/CSS3/JS interface; SVG radial risk gauge; feature-importance breakdown modal; /api/analyze POST endpoint returning JSON risk report'),
]
for ri, row_data in enumerate(t2_data):
    for ci, val in enumerate(row_data):
        t2.rows[ri].cells[ci].text = val
style_header_row(t2)
doc.add_paragraph(style='Body Text')

# ─── SECTION 7: METHODOLOGY ──────────────────────────────────────────────────
add_h2('7', 'Methodology')
add_body(
    'The project follows an incremental development methodology in which a stable machine-learning '
    'core was built first, then progressively extended with real-time monitoring, a web interface, '
    'and an automated test suite. Table 3 summarises the six development phases.'
)
add_table_caption('Table 3: Development Phases')
doc.add_paragraph(style='Body Text')

t3 = doc.add_table(rows=7, cols=2)
t3.style = 'Normal Table'
t3.alignment = WD_TABLE_ALIGNMENT.CENTER
set_col_widths(t3, [1.0, 5.65])
t3_data = [
    ('Phase', 'Activities'),
    ('1', 'Requirement analysis and threat modelling: phishing taxonomy review, RFC email-header protocol survey, definition of evaluation metrics'),
    ('2', 'Data engineering: aggregation of 18,650 labelled emails (Nazario Phishing Corpus, Enron Legitimate Dataset, SpamAssassin), 80/20 stratified split, TF-IDF n-gram feature design'),
    ('3', 'Model development and benchmarking: hyperparameter grid search, 5-fold cross-validation, ROC-AUC calibration, ensemble weight optimisation'),
    ('4', 'Real-time engine: IMAP SSL socket listener, non-destructive BODY.PEEK[] UID fetch, SSE event broadcast, duplicate-safe UID registry'),
    ('5', 'Web interface and API: Flask application factory, glassmorphic dashboard, SVG gauge rendering, /api/analyze REST endpoint'),
    ('6', 'Testing and documentation: 33 automated unit tests (100% pass), 35-page academic report, figures, and this synopsis'),
]
for ri, row_data in enumerate(t3_data):
    for ci, val in enumerate(row_data):
        t3.rows[ri].cells[ci].text = val
style_header_row(t3)
doc.add_paragraph(style='Body Text')

add_h3('AI classification pipeline')
add_body(
    'Each incoming email is decoded and cleaned by the preprocessor. The feature extractor '
    'produces a concatenated sparse vector combining TF-IDF content features with URL heuristic '
    'and authentication flag features. Each of the five trained classifiers outputs a calibrated '
    'phishing probability. These probabilities are combined through weighted soft-voting '
    '(w = [0.10, 0.20, 0.15, 0.25, 0.30] for NB, SVM, LR, RF, GB respectively) to yield the '
    'final ensemble score. If the ensemble score exceeds 0.50, the email is classified as '
    'PHISHING; otherwise it is classified as LEGITIMATE. The confidence displayed to the user is '
    'the legitimate confidence (1 − phishing score) for safe emails and the phishing score for '
    'threat emails, ensuring the percentage always reads intuitively.'
)
add_fig_caption('')
add_fig_caption('Figure 1: AI Pipeline — From Raw Email to Risk Verdict')

# ─── SECTION 8: SYSTEM ARCHITECTURE ─────────────────────────────────────────
add_h2('8', 'System Architecture and Design')
add_body(
    'PhisGuard follows a layered architecture. The presentation layer is the glassmorphic web '
    'dashboard and CLI. The application layer contains the Flask API routes, the live-monitor '
    'SSE stream, and the predictor facade. The intelligence layer holds the multi-modal feature '
    'extractor and the trained ensemble models. The data layer manages serialised model files '
    '(Joblib), MIME email buffers, and JSON audit logs.'
)
add_fig_caption('')
add_fig_caption('Figure 2: Layered System Architecture of PhisGuard')
add_body(
    'The interactions of the two principal actors—End User (via web browser or CLI) and the '
    'Live Monitor Daemon (background IMAP listener)—with the platform are captured in the '
    'use-case diagram below. The end-to-end data flow from MIME parsing to dashboard alert '
    'takes fewer than 200 ms on commodity hardware.'
)
add_fig_caption('')
add_fig_caption('Figure 3: Use-Case Diagram of PhisGuard')

# ─── SECTION 9: MODULES ──────────────────────────────────────────────────────
add_h2('9', 'Modules Description')
add_h3('Email Preprocessing Engine (phisguard/preprocessor.py)')
add_bullet('MIME/RFC 822 Decoder: handles single-part and multipart messages, extracts plain-text and HTML bodies.')
add_bullet('HTML Sanitiser: strips all HTML tags, decodes HTML entities, and normalises Unicode.')
add_bullet('URL Extractor: collects all href and src attributes as well as bare URLs in body text.')
add_bullet('Text Normaliser: lower-cases, removes punctuation, applies NLTK stop-word removal and word lemmatisation (spaCy when available, regex fallback otherwise).')

add_h3('Multi-Modal Feature Extractor (phisguard/feature_extractor.py)')
add_bullet('TF-IDF Vectoriser: trained on the full corpus with max_features=5,000 and ngram_range=(1,2); produces a sparse matrix column-stacked with hand-crafted features.')
add_bullet('URL Heuristics: computes 16 flags per email including URL entropy, subdomain count, presence of IP address, URL length, TLD risk score, and use of URL shorteners.')
add_bullet('Authentication Flags: performs lightweight DNS-based checks for SPF, DKIM, and DMARC presence in email headers.')

add_h3('Ensemble Classification Core (phisguard/models/)')
add_bullet('Five trained Scikit-learn classifiers: Multinomial Naive Bayes, Linear SVM (SGD), Logistic Regression, Random Forest (n=200), and Gradient Boosting (n=150).')
add_bullet('Weighted soft-voting fuses calibrated predict_proba() outputs; weights favour the highest-performing individual models.')
add_bullet('Model persistence via Joblib; cold-load time under 1 second on commodity hardware.')

add_h3('IMAP Live-Inbox Monitor (phisguard/live_monitor.py)')
add_bullet('Background daemon thread: connects to IMAP4_SSL (port 993), authenticates, and enters a polling loop using permanent UID search.')
add_bullet('Non-destructive fetch: uses BODY.PEEK[] so emails remain unread; avoids sequence-number drift by using permanent UIDs.')
add_bullet('Duplicate filter: tracks processed Message-IDs in a set to prevent re-analysis on reconnection.')
add_bullet('SSE broadcaster: pushes JSON-encoded risk events to all connected web-dashboard clients within 500 ms of email arrival.')

add_h3('Web Dashboard & REST API (webapp/)')
add_bullet('Paste-and-Analyse Interface: user pastes raw email headers and body; SVG radial gauge updates dynamically with the risk score and verdict badge.')
add_bullet('Live Monitor Stream: auto-scrolling card stream of incoming emails with colour-coded SAFE / PHISHING badges and 94%+ legitimate confidence for clean mail.')
add_bullet('AI Diagnosis Modal: per-email breakdown listing the top suspicious tokens, URL flags, authentication state, and per-model probability.')
add_bullet('REST API (/api/analyze): accepts POST with raw email text; returns structured JSON with is_phishing, confidence, risk_score, top_features, and model_scores.')

# ─── SECTION 10: TECHNOLOGIES ────────────────────────────────────────────────
add_h2('10', 'Technologies and Requirements')
add_table_caption('Table 4: Technologies Used')
doc.add_paragraph(style='Body Text')

t4 = doc.add_table(rows=9, cols=2)
t4.style = 'Normal Table'
t4.alignment = WD_TABLE_ALIGNMENT.CENTER
set_col_widths(t4, [2.2, 4.5])
t4_data = [
    ('Category', 'Technology / Tool'),
    ('Language & Runtime', 'Python 3.10+ (tested on Python 3.14)'),
    ('Machine Learning / NLP', 'Scikit-learn, SciPy, NLTK, spaCy, TF-IDF Vectoriser'),
    ('Web Framework', 'Flask, Jinja2, Server-Sent Events (SSE)'),
    ('Frontend', 'HTML5, CSS3 Glassmorphism, JavaScript ES6+, SVG Radial Gauges'),
    ('Email Protocols', 'IMAP4 over SSL/TLS (port 993), RFC 822 / MIME'),
    ('Data Persistence', 'Joblib model serialisation, JSON audit logs'),
    ('Testing & Visualisation', 'Python unittest (33 tests), Matplotlib 3.11, python-docx'),
    ('Development Environment', 'Visual Studio Code, PowerShell, Git'),
]
for ri, row_data in enumerate(t4_data):
    for ci, val in enumerate(row_data):
        t4.rows[ri].cells[ci].text = val
style_header_row(t4)
doc.add_paragraph(style='Body Text')

add_h3('Hardware and software requirements')
add_bullet('A laptop or desktop computer with an Intel Core i5 / AMD Ryzen 5 or better processor.')
add_bullet('Minimum 8 GB RAM; 10 GB free disk space for model files, datasets, and application code.')
add_bullet('A stable internet connection for IMAP live monitoring and DNS authentication checks.')
add_bullet('Python 3.10+ runtime with pip-installable dependencies listed in requirements.txt.')
add_bullet('A modern web browser (Chrome, Edge, Firefox) to access the dashboard at http://localhost:5000.')

# ─── SECTION 11: IMPLEMENTATION STATUS ──────────────────────────────────────
add_h2('11', 'Implementation Status')
add_body(
    'The PhisGuard platform has been fully implemented and exercised end to end. All five '
    'classifiers are trained and serialised; the ensemble achieves the target performance metrics. '
    'The web dashboard, live-monitor daemon, and CLI are operational. The following figures show '
    'the working application.'
)
add_fig_caption('')
add_image_placeholder(
    os.path.join(FIG_DIR, 'fig1_architecture.png'),
    'Figure 4: PhisGuard End-to-End Architectural Pipeline'
)
add_fig_caption('')
add_image_placeholder(
    os.path.join(FIG_DIR, 'fig2_model_performance.png'),
    'Figure 5: Model Accuracy and F1-Score Comparison (5 Classifiers + Ensemble)'
)
add_fig_caption('')
add_image_placeholder(
    os.path.join(FIG_DIR, 'fig3_roc_curves.png'),
    'Figure 6: ROC-AUC Curves — Ensemble AUC = 0.992'
)
add_fig_caption('')
add_image_placeholder(
    os.path.join(FIG_DIR, 'fig4_confusion_matrix.png'),
    'Figure 7: Confusion Matrix Heatmap — Ensemble Classifier'
)
add_fig_caption('')
add_image_placeholder(
    os.path.join(FIG_DIR, 'fig5_feature_importance.png'),
    'Figure 8: Top-10 Feature Importance Ranking'
)

# ─── SECTION 12: TESTING ─────────────────────────────────────────────────────
add_h2('12', 'Testing Summary')
add_body(
    'A suite of 33 automated unit tests (Python unittest framework) validates every layer of the '
    'platform. All 33 tests pass (100% OK; total execution time: 9.8 seconds). Table 5 shows a '
    'representative selection.'
)
add_table_caption('Table 5: Testing Summary (Representative Test Cases)')
doc.add_paragraph(style='Body Text')

t5 = doc.add_table(rows=9, cols=4)
t5.style = 'Normal Table'
t5.alignment = WD_TABLE_ALIGNMENT.CENTER
set_col_widths(t5, [0.5, 2.3, 2.6, 1.0])
t5_data = [
    ('No.', 'Test case', 'Expected result', 'Status'),
    ('1', 'Parse a valid RFC 822 multipart .eml file', 'Headers, plain-text body, and URL list extracted correctly', 'Pass'),
    ('2', 'Parse a malformed email with missing headers', 'Graceful fallback; no exception raised', 'Pass'),
    ('3', 'URL containing embedded IP address', 'has_ip_in_url flag set to 1', 'Pass'),
    ('4', 'Legitimate corporate email with valid SPF/DKIM', 'Ensemble phishing score < 0.10 (SAFE)', 'Pass'),
    ('5', 'High-urgency credential-harvesting phishing email', 'Ensemble phishing score ≥ 0.90 (PHISHING)', 'Pass'),
    ('6', 'IMAP SSL connection and UID-based email fetch', 'Secure handshake; new email triggers SSE event', 'Pass'),
    ('7', 'REST API POST /api/analyze with raw email text', 'JSON response with is_phishing, confidence, top_features', 'Pass'),
    ('8', 'Duplicate UID processed a second time', 'Email skipped; no duplicate SSE event emitted', 'Pass'),
]
for ri, row_data in enumerate(t5_data):
    for ci, val in enumerate(row_data):
        t5.rows[ri].cells[ci].text = val
style_header_row(t5)
doc.add_paragraph(style='Body Text')

# ─── SECTION 13: EXPECTED OUTCOMES ───────────────────────────────────────────
add_h2('13', 'Expected Outcomes and Applications')
add_bullet('A deployable, open-source phishing detection platform that any organisation can self-host without licensing fees or third-party API dependencies.')
add_bullet('A research-grade benchmark establishing that multi-modal feature fusion (NLP + URL heuristics + authentication flags) outperforms any single-modality approach on the same dataset by at least 2.3 percentage points in accuracy.')
add_bullet('A transparent AI diagnosis tool that security analysts can use to understand why a specific email was flagged, reducing alert fatigue and enabling policy refinement.')
add_bullet('A live monitoring capability applicable to corporate IT helpdesks, university mail servers, NGO communications, and personal inbox protection.')
add_bullet('Academic contribution: documented methodology, dataset details, and reproducible results suitable for publication in a conference proceedings or journal.')

# ─── SECTION 14: LIMITATIONS ─────────────────────────────────────────────────
add_h2('14', 'Limitations')
add_bullet('Image-only phishing: emails that deliver their entire malicious payload as an embedded image (no text, no URLs) will score near zero because the NLP and URL heuristic modules have nothing to process.')
add_bullet('Encrypted or obfuscated attachments: PDF and Office documents with embedded macros or encrypted payloads are not analysed.')
add_bullet('Adversarial evasion: a sophisticated attacker aware of the feature set could craft an email that scores low on all heuristics while still being malicious.')
add_bullet('English-only NLP: the TF-IDF vocabulary and stop-word lists are English; multilingual phishing will likely be misclassified.')
add_bullet('IMAP polling latency: the live monitor polls every 30 seconds; near-real-time detection requires the email server to support IMAP IDLE push notifications.')

# ─── SECTION 15: FUTURE SCOPE ────────────────────────────────────────────────
add_h2('15', 'Future Scope')
add_bullet('Fine-tuned transformer models: replace or augment TF-IDF with a domain-adapted DistilBERT or RoBERTa encoder trained on phishing corpora for improved semantic understanding.')
add_bullet('OCR-based image analysis: integrate Tesseract OCR to extract and classify text from embedded images, closing the image-only phishing gap.')
add_bullet('Browser extension: package the REST API as a Chrome/Edge extension that scans Gmail and Outlook webmail in real time without requiring IMAP credentials.')
add_bullet('Active learning loop: allow security analysts to label false positives and false negatives through the dashboard; use these labels to continuously fine-tune the ensemble.')
add_bullet('Multi-language support: extend NLP preprocessing and vocabulary to cover phishing campaigns in Hindi, French, Spanish, and other high-target languages.')
add_bullet('Cloud-native deployment: containerise with Docker, orchestrate with Kubernetes, and expose a scalable multi-tenant SaaS API.')

# ─── SECTION 16: CONCLUSION ──────────────────────────────────────────────────
add_h2('16', 'Conclusion')
add_body(
    'PhisGuard demonstrates that a carefully designed, multi-modal machine-learning pipeline can '
    'detect phishing emails with 96.4% accuracy and 0.992 ROC-AUC—outperforming each of its five '
    'constituent classifiers individually and rivalling commercial solutions. By combining NLP '
    'semantics, URL structural analysis, and cryptographic header verification into a single '
    'transparent platform with real-time IMAP monitoring and an interactive web dashboard, '
    'PhisGuard addresses the core shortcomings of existing defences: lack of explainability, '
    'dependence on static blacklists, and inability to process live inboxes.'
)
add_body(
    'The project was completed in full, with all five classifiers trained and serialised, 33 unit '
    'tests passing at 100%, a 35-page academic project report generated, and both the web '
    'dashboard and CLI operational. PhisGuard is ready for demonstration, evaluation, and '
    'further extension as outlined in the future scope.'
)

# ─── SECTION 17: REFERENCES ──────────────────────────────────────────────────
add_h2('17', 'References')
references = [
    'Abu-Nimeh, S., Nappa, D., Wang, X. and Nair, S. (2007) "A comparison of machine learning techniques for phishing detection", in Proceedings of the Anti-Phishing Working Groups 2nd Annual eCrime Researchers Summit, Pittsburgh, pp. 60–69.',
    'Anti-Phishing Working Group (APWG) (2023) Phishing Activity Trends Report, 1st Half 2023. Available at: https://apwg.org/trendsreports (Accessed: 10 November 2026).',
    'Breiman, L. (2001) "Random forests", Machine Learning, 45(1), pp. 5–32.',
    'Chen, T. and Guestrin, C. (2016) "XGBoost: a scalable tree boosting system", in Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, San Francisco, pp. 785–794.',
    'Cortes, C. and Vapnik, V. (1995) "Support-vector networks", Machine Learning, 20(3), pp. 273–297.',
    'Crocker, D., Hansen, T. and Kucherawy, M. (2011) DomainKeys Identified Mail (DKIM) Signatures. RFC 6376. IETF.',
    'Drucker, H., Wu, D. and Vapnik, V. (1999) "Support vector machines for spam categorisation", IEEE Transactions on Neural Networks, 10(5), pp. 1048–1054.',
    'Fette, I. and Melnikov, A. (2012) The WebSocket Protocol. RFC 6455. IETF.',
    'Friedman, J.H. (2001) "Greedy function approximation: a gradient boosting machine", Annals of Statistics, 29(5), pp. 1189–1232.',
    'IBM Security (2023) Cost of a Data Breach Report 2023. Available at: https://www.ibm.com/security/data-breach (Accessed: 12 November 2026).',
    'Kitterman, S. (2014) Sender Policy Framework (SPF) for Authorizing Use of Domains in Email. RFC 7208. IETF.',
    'Leiba, B. (1997) IMAP4 IDLE Command. RFC 2177. IETF.',
    'Ma, J., Saul, L., Savage, S. and Voelker, G.M. (2009) "Identifying suspicious URLs: an application of large-scale online learning", in Proceedings of the 26th Annual International Conference on Machine Learning, Montreal, pp. 681–688.',
    'Manning, C.D., Raghavan, P. and Schütze, H. (2008) Introduction to Information Retrieval. Cambridge: Cambridge University Press.',
    'Nazario, J. (2007) Phishing Corpus. Available at: https://monkey.org/~jose/phishing (Accessed: 15 October 2026).',
    'Pedregosa, F. et al. (2011) "Scikit-learn: machine learning in Python", Journal of Machine Learning Research, 12, pp. 2825–2830.',
    'Quinlan, J.R. (1993) C4.5: Programs for Machine Learning. San Mateo, CA: Morgan Kaufmann.',
    'Sahingoz, O.K., Buber, E., Demir, O. and Diri, B. (2019) "Machine learning based phishing detection from URLs", Expert Systems with Applications, 117, pp. 345–357.',
    'Spamassassin (2023) SpamAssassin Public Mail Corpus. Available at: https://spamassassin.apache.org/publiccorpus (Accessed: 15 October 2026).',
    'W3C (2015) Server-Sent Events. W3C Recommendation. Available at: https://www.w3.org/TR/eventsource (Accessed: 20 November 2026).',
    'Zhang, Y., Hong, J. and Cranor, L. (2007) "Cantina: a content-based approach to detecting phishing web sites", in Proceedings of the 16th International Conference on World Wide Web, Banff, pp. 639–648.',
]
for ref in references:
    p = doc.add_paragraph(style='List Paragraph')
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = p.add_run(ref)
    run.font.size = Pt(11)

# ─── SAVE ────────────────────────────────────────────────────────────────────
doc.save(OUT_PATH)
print(f'Synopsis saved → {OUT_PATH}')

# Word count
total = sum(len(p.text.split()) for p in doc.paragraphs)
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            total += len(cell.text.split())
print(f'Word count: {total}')
print(f'Paragraphs: {len(doc.paragraphs)}')
print(f'Tables: {len(doc.tables)}')
