import re


HEADING_ALIASES = {
    "summary": [
        "summary",
        "professional summary",
        "profile",
        "about me",
        "career objective",
        "objective",
    ],

    "skills": [
        "skills",
        "technical skills",
        "key skills",
        "technical competencies",
        "expertise",
    ],

    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
    ],

    "projects": [
        "projects",
        "personal projects",
        "academic projects",
        "key projects",
    ],

    "education": [
        "education",
        "academic background",
        "educational qualifications",
        "qualifications",
    ],

    "certifications": [
        "certifications",
        "certificates",
        "licenses",
        "courses",
    ],

    "achievements": [
        "achievements",
        "awards",
        "accomplishments",
    ],

    "languages": [
        "languages",
        "language proficiency",
    ],
}


def normalize_heading(heading):
    """
    Convert a resume heading into a standard section name.
    """

    heading = heading.strip().lower()

    for standard_name, aliases in HEADING_ALIASES.items():
        if heading in aliases:
            return standard_name

    # Preserve headings that are not recognized
    return heading




def detect_heading(line):
    """
    Detect recognized headings and likely unknown uppercase headings.
    """

    line = line.strip()

    if not line:
        return None

    cleaned_line = re.sub(r"[:\-]+$", "", line).strip()
    heading_lower = cleaned_line.lower()

    # Check all known aliases, including canonical names
    for standard_name, aliases in HEADING_ALIASES.items():
        if heading_lower == standard_name or heading_lower in aliases:
            return standard_name

    # Detect unknown headings written in uppercase
    words = cleaned_line.split()

    if (
        cleaned_line.isupper()
        and 2 <= len(words) <= 4
        and len(cleaned_line) <= 40
        and re.fullmatch(r"[A-Z][A-Z &/()-]*", cleaned_line)
    ):
        return heading_lower

    return None





def split_resume_sections(resume_text):
    """
    Split extracted resume text into dynamic sections.
    """

    sections = {}
    current_section = "personal_information"

    sections[current_section] = []

    for line in resume_text.splitlines():

        line = line.strip()

        if not line:
            continue

        detected_heading = detect_heading(line)

        if detected_heading:
            current_section = detected_heading

            if current_section not in sections:
                sections[current_section] = []

            continue

        sections[current_section].append(line)

    # Convert lists into clean strings
    cleaned_sections = {}

    for section_name, content in sections.items():

        section_text = "\n".join(content).strip()

        if section_text:
            cleaned_sections[section_name] = section_text

    return cleaned_sections


def extract_contact_details(resume_text):
    """
    Extract basic contact details from resume text.
    """

    # Extract email
    email_match = re.search(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        resume_text
    )

    email = email_match.group(0) if email_match else None

    # Extract URLs
    urls = re.findall(
        r"https?://[^\s<>]+",
        resume_text,
        re.IGNORECASE
    )

    # Remove common trailing punctuation
    urls = [url.rstrip(".,;)]}") for url in urls]

    linkedin = next(
        (url for url in urls if "linkedin.com" in url.lower()),
        None
    )

    github = next(
        (url for url in urls if "github.com" in url.lower()),
        None
    )

    portfolio = next(
        (
            url for url in urls
            if "linkedin.com" not in url.lower()
            and "github.com" not in url.lower()
        ),
        None
    )

    # Extract phone number
    phone_match = re.search(
        r"(?<!\w)(?:\+?\d{1,3}[-.\s]?)?"
        r"(?:\(?\d{2,5}\)?[-.\s]?)?"
        r"\d{3,5}[-.\s]?\d{3,5}(?!\w)",
        resume_text
    )

    phone = phone_match.group(0).strip() if phone_match else None

    return {
        "email": email,
        "phone": phone,
        "linkedin": linkedin,
        "github": github,
        "portfolio": portfolio,
    }



def extract_candidate_name(resume_text):
    """
    Extract a likely candidate name from the beginning of a resume.
    """

    lines = resume_text.splitlines()

    for line in lines[:10]:

        line = line.strip()

        if not line:
            continue

        # Skip lines containing email addresses
        if re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", line):
            continue

        # Skip URLs
        if re.search(r"https?://|www\.", line, re.IGNORECASE):
            continue

        # Skip phone numbers
        if re.search(r"\+?\d[\d\s().-]{7,}\d", line):
            continue

        # Skip common professional titles
        if line.lower() in [
            "python developer",
            "software developer",
            "web developer",
            "backend developer",
            "frontend developer",
            "full stack developer",
            "software engineer",
        ]:
            continue

        # Accept a likely name with 2–4 alphabetic words
        if (
            2 <= len(line.split()) <= 4
            and re.fullmatch(r"[A-Za-z][A-Za-z .'-]*", line)
        ):
            return line

    return None



SKILL_KEYWORDS = [
    "Python",
    "Django",
    "Django REST Framework",
    "DRF",
    "JavaScript",
    "HTML",
    "CSS",
    "React",
    "Node.js",
    "Express.js",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "REST API",
    "Git",
    "GitHub",
    "Docker",
    "AWS",
    "Machine Learning",
    "Data Analysis",
]


SKILL_ALIASES = {
    "Django REST Framework": [
        "Django REST Framework",
        "DRF",
    ],

    "Node.js": [
        "Node.js",
        "NodeJS",
    ],

    "PostgreSQL": [
        "PostgreSQL",
        "Postgres",
    ],

    "JavaScript": [
        "JavaScript",
        "JS",
    ],

    "GitHub": [
        "GitHub",
    ],
}



def extract_candidate_skills(sections):
    """
    Extract skills and normalize aliases into canonical names.
    """

    skills_text = sections.get("skills", "")

    found_skills = []

    # Check aliases first
    for canonical_skill, aliases in SKILL_ALIASES.items():

        for alias in aliases:

            pattern = r"(?<!\w)" + re.escape(alias) + r"(?!\w)"

            if re.search(pattern, skills_text, re.IGNORECASE):
                found_skills.append(canonical_skill)
                break

    # Check remaining skills
    for skill in SKILL_KEYWORDS:

        if any(skill.lower() == alias.lower()
               for aliases in SKILL_ALIASES.values()
               for alias in aliases):
            continue

        pattern = r"(?<!\w)" + re.escape(skill) + r"(?!\w)"

        if re.search(pattern, skills_text, re.IGNORECASE):
            found_skills.append(skill)

    return list(dict.fromkeys(found_skills))



def extract_candidate_profile(resume_text):
    """
    Extract candidate information and organize it
    into a structured profile.
    """

    # Split resume into sections
    sections = split_resume_sections(resume_text)

    # Extract contact information
    contact_details = extract_contact_details(resume_text)

    # Extract candidate name
    candidate_name = extract_candidate_name(resume_text)

    # Extract skills
    skills = extract_candidate_skills(sections)
    experience_details = structure_experience_entries(sections)
    education_details = extract_education_entries(sections)
    certification_details = extract_certification_entries(sections)

    return {
        "name": candidate_name,
        "email": contact_details["email"],
        "phone": contact_details["phone"],
        "linkedin": contact_details["linkedin"],
        "github": contact_details["github"],
        "portfolio": contact_details["portfolio"],
        "skills": skills,
        "summary": sections.get("summary"),
        "experience": experience_details,
        "education": education_details,
        "projects": sections.get("projects"),
        "certifications": certification_details,
        "additional_sections": {
            key: value
            for key, value in sections.items()
            if key not in [
                "personal_information",
                "summary",
                "skills",
                "experience",
                "education",
                "projects",
                "certifications",
            ]
        },
        "raw_text": resume_text,
    }



def extract_experience_entries(sections):
    """
    Split experience text into entries using employment date ranges.
    Preserve the original text rather than guessing company or job titles.
    """

    experience_text = sections.get("experience", "")

    if not experience_text:
        return []

    date_pattern = re.compile(
        r"\b(?:"
        r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
        r"[a-z]*\.?\s+\d{4}"
        r"|"
        r"\d{4}"
        r")\s*[-–—to]+\s*"
        r"(?:"
        r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
        r"[a-z]*\.?\s+\d{4}"
        r"|"
        r"\d{4}"
        r"|Present|Current"
        r")\b",
        re.IGNORECASE
    )

    lines = experience_text.splitlines()

    entries = []
    current_entry = []

    for line in lines:

        line = line.strip()

        if not line:
            continue

        # A new date range indicates a possible new employment entry
        if date_pattern.search(line) and current_entry:

            entries.append("\n".join(current_entry).strip())
            current_entry = []

        current_entry.append(line)

    if current_entry:
        entries.append("\n".join(current_entry).strip())

    return [
        {
            "details": entry
        }
        for entry in entries
    ]


def extract_date_range(text):
    """
    Extract start and end dates from an experience entry.
    """

    date_pattern = re.compile(
        r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
        r"[a-z]*\.?\s+\d{4}|\d{4})"
        r"\s*[-–—to]+\s*"
        r"(Present|Current|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
        r"[a-z]*\.?\s+\d{4}|\d{4})",
        re.IGNORECASE
    )

    match = date_pattern.search(text)

    if not match:
        return None, None

    return match.group(1), match.group(2)


def structure_experience_entries(sections):
    """
    Convert experience entries into structured records.
    """

    entries = extract_experience_entries(sections)

    structured_entries = []

    for entry in entries:

        details = entry["details"]
        lines = [line.strip() for line in details.splitlines() if line.strip()]

        start_date, end_date = extract_date_range(details)

        # Remove date-containing lines from descriptive content
        non_date_lines = [
            line for line in lines
            if not re.search(r"\b(?:19|20)\d{2}\b", line)
            and not re.search(r"\b(?:Present|Current)\b", line, re.IGNORECASE)
        ]

        job_title = non_date_lines[0] if non_date_lines else None
        company = non_date_lines[1] if len(non_date_lines) > 1 else None

        description_lines = non_date_lines[2:] if len(non_date_lines) > 2 else []

        structured_entries.append({
            "job_title": job_title,
            "company": company,
            "start_date": start_date,
            "end_date": end_date,
            "description": "\n".join(description_lines) or None,
            "raw_details": details,
        })

    return structured_entries



EDUCATION_KEYWORDS = [
    "bachelor",
    "master",
    "b.tech",
    "b.e.",
    "m.tech",
    "m.e.",
    "bca",
    "mca",
    "b.sc",
    "m.sc",
    "b.com",
    "m.com",
    "mba",
    "phd",
    "diploma",
    "higher secondary",
    "secondary education",
    "10th",
    "12th",
]


def extract_education_entries(sections):
    """
    Extract likely education records while preserving original details.
    """

    education_text = sections.get("education", "")

    if not education_text:
        return []

    lines = [
        line.strip()
        for line in education_text.splitlines()
        if line.strip()
    ]

    entries = []
    current_entry = []

    for line in lines:

        is_new_qualification = any(
            re.search(
                r"(?<!\w)" + re.escape(keyword) + r"(?!\w)",
                line,
                re.IGNORECASE
            )
            for keyword in EDUCATION_KEYWORDS
        )

        if is_new_qualification and current_entry:
            entries.append("\n".join(current_entry))
            current_entry = []

        current_entry.append(line)

    if current_entry:
        entries.append("\n".join(current_entry))

    structured_entries = []

    for entry in entries:

        year_match = re.search(
            r"\b(?:19|20)\d{2}\b",
            entry
        )

        structured_entries.append({
            "qualification": next(
                (
                    line for line in entry.splitlines()
                    if any(
                        re.search(
                            r"(?<!\w)" + re.escape(keyword) + r"(?!\w)",
                            line,
                            re.IGNORECASE
                        )
                        for keyword in EDUCATION_KEYWORDS
                    )
                ),
                None
            ),
            "graduation_year": (
                year_match.group(0) if year_match else None
            ),
            "details": entry,
        })

    return structured_entries



def extract_certification_entries(sections):
    """
    Extract certification details from the resume.
    """

    certification_text = sections.get("certifications", "")

    if not certification_text:
        return []

    lines = [
        line.strip()
        for line in certification_text.splitlines()
        if line.strip()
    ]

    certifications = []

    for line in lines:

        certifications.append({
            "name": line,
            "details": line,
        })

    return certifications



def validate_candidate_profile(profile):
    """
    Validate extracted candidate data.
    Return warnings without deleting extracted information.
    """

    warnings = []

    # Validate candidate name
    if not profile.get("name"):
        warnings.append("Candidate name could not be identified.")

    # Validate email
    email = profile.get("email")

    if not email:
        warnings.append("Email address not found.")
    elif not re.fullmatch(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        email
    ):
        warnings.append("Email address format appears invalid.")

    # Validate phone
    if not profile.get("phone"):
        warnings.append("Phone number not found.")

    # Validate skills
    if not profile.get("skills"):
        warnings.append("No recognized skills found.")

    # Validate experience
    for index, experience in enumerate(
        profile.get("experience", []), start=1
    ):
        if not experience.get("job_title"):
            warnings.append(
                f"Experience entry {index} has no job title."
            )

        if not experience.get("start_date"):
            warnings.append(
                f"Experience entry {index} has no start date."
            )

    # Validate education
    if not profile.get("education"):
        warnings.append("Education details not found.")

    return {
        "is_valid": len(warnings) == 0,
        "warnings": warnings,
    }


def calculate_profile_completeness(profile):
    fields = {
        "name": profile.get("name"),
        "email": profile.get("email"),
        "phone": profile.get("phone"),
        "linkedin": profile.get("linkedin"),
        "github": profile.get("github"),
        "skills": profile.get("skills"),
        "summary": profile.get("summary"),
        "experience": profile.get("experience"),
        "education": profile.get("education"),
        "projects": profile.get("projects"),
        "certifications": profile.get("certifications"),
    }

    completed_fields = [
        value for value in fields.values()
        if value
    ]

    total_fields = len(fields)
    completed_count = len(completed_fields)

    score = round((completed_count / total_fields) * 100)

    return {
        "score": score,
        "completed_fields": completed_count,
        "total_fields": total_fields,
        "missing_fields": [
            field for field, value in fields.items()
            if not value
        ]
    }


def calculate_extraction_confidence(profile):
    confidence = {}

    confidence["name"] = (
        "high" if profile.get("name") else "low"
    )

    confidence["email"] = (
        "high" if profile.get("email") else "low"
    )

    confidence["phone"] = (
        "medium" if profile.get("phone") else "low"
    )

    confidence["skills"] = (
        "medium" if profile.get("skills") else "low"
    )

    confidence["experience"] = (
        "medium" if profile.get("experience") else "low"
    )

    confidence["education"] = (
        "medium" if profile.get("education") else "low"
    )

    return confidence



def analyze_resume(resume_text):
    structured_profile = extract_candidate_profile(resume_text)

    profile_validation = validate_candidate_profile(
        structured_profile
    )

    profile_completeness = calculate_profile_completeness(
        structured_profile
    )

    extraction_confidence = calculate_extraction_confidence(
        structured_profile
    )

    return {
        "structured_profile": structured_profile,
        "profile_validation": profile_validation,
        "profile_completeness": profile_completeness,
        "extraction_confidence": extraction_confidence,
    }
