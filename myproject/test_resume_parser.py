
from services.resume_parser import extract_resume_text

# Replace this with an actual resume file path
file_path = r"D:\ZecPath_AI Activities\Demo_project\Project\myproject\media\resume\old_Sayidh_Resume.pdf"

try:
    text = extract_resume_text(file_path)

    print("\n========== EXTRACTED RESUME TEXT ==========\n")
    print(text)

    print("\n========== EXTRACTION SUMMARY ==========\n")
    print("Total characters:", len(text))

except Exception as e:
    print("Resume extraction failed:", str(e))
