
import pdfplumber
from docx import Document
import os
import re


def extract_text_from_pdf(file_path):
    """Extract text from PDF resume."""

    extracted_text = ""

    with pdfplumber.open(file_path) as pdf:

        for page in pdf.pages:

            page_text = page.extract_text()

            if page_text:
                extracted_text += page_text + "\n"

    return extracted_text


def extract_text_from_docx(file_path):
    """Extract text from DOCX resume."""

    document = Document(file_path)

    extracted_text = ""

    # Extract paragraphs
    for paragraph in document.paragraphs:
        extracted_text += paragraph.text + "\n"

    # Extract tables
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                extracted_text += cell.text + " "

            extracted_text += "\n"

    return extracted_text



def extract_resume_text(file_path):
    """Extract and clean resume text."""

    extension = os.path.splitext(file_path)[1].lower()

    if extension == ".pdf":
        extracted_text = extract_text_from_pdf(file_path)

    elif extension == ".docx":
        extracted_text = extract_text_from_docx(file_path)

    else:
        raise ValueError("Unsupported resume format.")

    cleaned_text = clean_resume_text(extracted_text)

    return cleaned_text




def clean_resume_text(text):
    """Clean and normalize extracted resume text."""

    # Replace multiple spaces and tabs with a single space
    text = re.sub(r'[ \t]+', ' ', text)

    # Remove excessive blank lines
    text = re.sub(r'\n+', '\n', text)

    # Remove unnecessary special characters
    text = re.sub(r'[^\w\s@.+/#(),:%&-]', '', text)

    # Remove leading and trailing spaces
    text = text.strip()

    return text
