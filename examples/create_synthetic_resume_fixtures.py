from pathlib import Path

from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


OUTPUT_DIR = Path(__file__).resolve().parent

LINES = [
    "Synthetic AI Engineer",
    "AI/ML Engineer",
    "email: synthetic.ai.engineer@example.com",
    "phone: +1-555-010-2026",
    "Location: Boston, MA",
    "LinkedIn: https://www.linkedin.com/in/synthetic-ai-engineer",
    "Portfolio: https://synthetic.example.com",
    "",
    "Professional Summary",
    "Synthetic AI/ML engineer with experience building machine-learning pipelines, "
    "model evaluation workflows and documented model monitoring systems.",
    "",
    "Technical Skills",
    "Programming Languages: Python, SQL",
    "AI and Machine Learning: PyTorch, scikit-learn",
    "Frameworks: FastAPI",
    "Cloud and DevOps: Docker, Kubernetes",
    "Databases: PostgreSQL",
    "",
    "Employment",
    "Machine Learning Engineer | Fictional Northstar Analytics",
    "January 2024 – Present",
    "Responsibilities:",
    "- Developed and maintained model evaluation pipelines.",
    "- Implemented synthetic batch-processing and monitoring workflows.",
    "Achievements:",
    "- Reduced synthetic batch processing time by 20%.",
    "Technologies: Python, PyTorch, SQL, Docker",
    "",
    "Python Developer | Fictional Cedar Software",
    "January 2020 – December 2023",
    "Responsibilities:",
    "- Built internal API services for engineering teams.",
    "- Automated fifteen recurring reporting workflows.",
    "Achievements:",
    "- Reduced recurring report completion time by 35%.",
    "Technologies: Python, FastAPI, PostgreSQL",
    "",
    "Projects",
    "Synthetic Model Monitoring Platform | Python, FastAPI, Docker, PostgreSQL",
    "Synthetic Document Intelligence Service | PyTorch, SQL",
    "",
    "Education",
    "Fictional State University | Bachelor of Science in Computer Science, 2020",
    "",
    "Certifications",
    "Synthetic Machine Learning Certificate | Fictional Learning Institute",
]


def generate_pdf() -> None:
    path = OUTPUT_DIR / "synthetic_ai_ml_master_resume.pdf"
    pdf = canvas.Canvas(str(path), pagesize=letter)
    pdf.setTitle("Synthetic AI/ML Master Resume")
    y = 740
    for line in LINES:
        if y < 70:
            pdf.showPage()
            y = 740
        pdf.drawString(50, y, line[:110])
        y -= 18
    pdf.save()


def generate_docx() -> None:
    path = OUTPUT_DIR / "synthetic_ai_ml_master_resume.docx"
    document = Document()
    for line in LINES:
        if line:
            document.add_paragraph(line)
    document.save(path)


if __name__ == "__main__":
    generate_pdf()
    generate_docx()
