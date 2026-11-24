"""Fixed sample data shared by the agent test scripts.

Each single-agent test uses these so it makes exactly ONE API call,
instead of re-running the earlier agents to build its inputs.
"""

from resume.schemas.application import (
    ApplicationAnswer,
    ApplicationField,
    ApplicationFieldType,
    ApplicationPreparation,
)
from resume.schemas.candidate import (
    CandidateProfile,
    Education,
    Link,
    SkillGroup,
    WorkExperience,
)
from resume.schemas.cover_letter import CoverLetter
from resume.schemas.job import JobAnalysis, JobRequirement
from resume.schemas.tailored_resume import (
    TailoredEducation,
    TailoredExperience,
    TailoredResume,
)
from resume.scripts.test_resume_parser import SAMPLE_RESUME  # noqa: F401

SAMPLE_JOB = """
Senior AI Engineer
Acme Fintech Ltd - Nairobi, Kenya (Hybrid)
Full-time

About the role
We are looking for a Senior AI Engineer to design and ship LLM-powered
features for our payments platform used across East Africa.

Responsibilities
- Build and deploy LLM agents and RAG pipelines in production.
- Develop backend services in Python.
- Collaborate with frontend engineers working in React and TypeScript.
- Mentor junior engineers and review code.

Requirements
- 5+ years of professional software engineering experience.
- Strong Python skills.
- Hands-on experience with LangChain or LangGraph.
- Experience with PostgreSQL.
- Bachelor's degree in Computer Science, IT or a related field.

Nice to have
- Fintech or payments experience.
- Experience with AWS.
- French language skills.
"""

# Output of the Resume Parser on SAMPLE_RESUME (from a real run).
SAMPLE_CANDIDATE = CandidateProfile(
    full_name="MASU MUHINDO JOSEPH",
    email="masu@example.com",
    phone="+256 700 000000",
    location="Kampala, Uganda",
    professional_summary=(
        "Software Engineer and AI Engineer with over 6 years of experience "
        "building production software, fintech applications, and AI-powered "
        "systems. Experienced in Python, JavaScript, TypeScript, React, "
        "Node.js, and machine learning."
    ),
    links=[Link(label="GitHub", url="https://github.com/example-candidate")],
    skills=[
        "Python", "Java", "JavaScript", "TypeScript", "React", "Next.js",
        "Node.js", "Django", "Spring Boot", "PostgreSQL", "LangChain",
        "LangGraph", "Machine Learning", "RAG", "LLM Agents",
    ],
    skill_groups=[
        SkillGroup(category="Languages",
                   skills=["Python", "Java", "JavaScript", "TypeScript"]),
        SkillGroup(category="Frontend", skills=["React", "Next.js"]),
        SkillGroup(category="Backend and Data",
                   skills=["Node.js", "Django", "Spring Boot", "PostgreSQL"]),
        SkillGroup(category="Applied AI",
                   skills=["LangChain", "LangGraph", "Machine Learning", "RAG",
                           "LLM Agents"]),
    ],
    work_experience=[
        WorkExperience(
            company="Shwary",
            position="Software Engineer & Co-Founder",
            location="Remote",
            start_date="September 2025",
            end_date="Present",
            responsibilities=[
                "Build digital payment infrastructure for underserved "
                "communities across East Africa.",
                "Develop full-stack application features using TypeScript "
                "and React.",
                "Contribute to product architecture and technical decisions.",
            ],
            technologies=["TypeScript", "React"],
        ),
        WorkExperience(
            company="VizionMate",
            position="Frontend Team Lead",
            location="Remote",
            start_date="April 2025",
            end_date="June 2026",
            responsibilities=[
                "Led frontend development and coordinated engineering "
                "activities.",
                "Reviewed code and maintained frontend development standards.",
                "Built user interfaces using React and TypeScript.",
            ],
            technologies=["React", "TypeScript"],
        ),
        WorkExperience(
            company="QuariLabs",
            position="Full-Stack Engineer",
            location="Uganda",
            start_date="February 2022",
            end_date="April 2024",
            responsibilities=[
                "Developed full-stack web applications.",
                "Built backend services using Python and Java.",
                "Worked with PostgreSQL and modern frontend frameworks.",
            ],
            technologies=["Python", "Java", "PostgreSQL"],
        ),
    ],
    education=[
        Education(
            institution="International University of East Africa",
            qualification="Bachelor of Information Technology",
            field_of_study="Information Technology",
            graduation_date="2021",
            grade="CGPA: 4.38/5.00",
        )
    ],
    languages=["English", "French", "Swahili"],
)

# Hand-written equivalent of the Job Analyzer output for SAMPLE_JOB.
SAMPLE_JOB_ANALYSIS = JobAnalysis(
    job_title="Senior AI Engineer",
    company_name="Acme Fintech Ltd",
    location="Nairobi, Kenya (Hybrid)",
    employment_type="Full-time",
    seniority_level="Senior",
    job_summary=(
        "Design and ship LLM-powered features for a payments platform "
        "used across East Africa."
    ),
    responsibilities=[
        "Build and deploy LLM agents and RAG pipelines in production.",
        "Develop backend services in Python.",
        "Collaborate with frontend engineers working in React and TypeScript.",
        "Mentor junior engineers and review code.",
    ],
    required_skills=["Python", "LangChain", "LangGraph", "PostgreSQL"],
    preferred_skills=["AWS", "French"],
    technical_requirements=["LLM agents", "RAG pipelines", "Python backend services"],
    soft_skills=["Mentoring", "Collaboration", "Code review"],
    education_requirements=["Bachelor's degree in Computer Science, IT or related field"],
    experience_requirements=["5+ years of professional software engineering"],
    keywords=["LLM", "RAG", "LangChain", "LangGraph", "Python", "PostgreSQL",
              "payments", "fintech"],
    requirements=[
        JobRequirement(requirement="5+ years software engineering",
                       category="experience", importance="required"),
        JobRequirement(requirement="Python", category="technical_skill",
                       importance="required"),
        JobRequirement(requirement="LangChain or LangGraph",
                       category="technical_skill", importance="required"),
        JobRequirement(requirement="PostgreSQL", category="technical_skill",
                       importance="required"),
        JobRequirement(requirement="Bachelor's in CS/IT", category="education",
                       importance="required"),
        JobRequirement(requirement="Fintech or payments experience",
                       category="experience", importance="preferred"),
        JobRequirement(requirement="AWS", category="technical_skill",
                       importance="preferred"),
        JobRequirement(requirement="French", category="language",
                       importance="preferred"),
    ],
)

# Minimal tailored resume / cover letter, used as input to the
# Application Assistant test.
SAMPLE_TAILORED_RESUME = TailoredResume(
    full_name=SAMPLE_CANDIDATE.full_name,
    email=SAMPLE_CANDIDATE.email,
    phone=SAMPLE_CANDIDATE.phone,
    location=SAMPLE_CANDIDATE.location,
    professional_title="AI Engineer",
    professional_summary=(
        "Software and AI Engineer with 6+ years building production systems, "
        "including fintech payment infrastructure and LLM agents with "
        "LangChain and LangGraph."
    ),
    links=SAMPLE_CANDIDATE.links,
    skills=SAMPLE_CANDIDATE.skills,
    # Tailor puts the most relevant category first.
    skill_groups=[SAMPLE_CANDIDATE.skill_groups[3], *SAMPLE_CANDIDATE.skill_groups[:3]],
    work_experience=[
        TailoredExperience(**w.model_dump())
        for w in SAMPLE_CANDIDATE.work_experience
    ],
    education=[
        TailoredEducation(**e.model_dump()) for e in SAMPLE_CANDIDATE.education
    ],
    languages=SAMPLE_CANDIDATE.languages,
)

SAMPLE_COVER_LETTER = CoverLetter(
    company_name="Acme Fintech Ltd",
    job_title="Senior AI Engineer",
    salutation="Dear Hiring Manager,",
    opening_paragraph=(
        "I am applying for the Senior AI Engineer role at Acme Fintech Ltd."
    ),
    body_paragraphs=[
        "At Shwary I build digital payment infrastructure for East Africa, "
        "and I work with Python, LangChain and LangGraph."
    ],
    closing_paragraph="I would welcome the chance to discuss the role.",
    sign_off="Sincerely,\nMasu Muhindo Joseph",
    full_text=(
        "Dear Hiring Manager,\n\nI am applying for the Senior AI Engineer "
        "role at Acme Fintech Ltd.\n\nAt Shwary I build digital payment "
        "infrastructure for East Africa, and I work with Python, LangChain "
        "and LangGraph.\n\nI would welcome the chance to discuss the role.\n\n"
        "Sincerely,\nMasu Muhindo Joseph"
    ),
)

SAMPLE_FIELDS = [
    ApplicationField(field_id="full_name", label="Full name",
                     field_type=ApplicationFieldType.TEXT, required=True),
    ApplicationField(field_id="email", label="Email address",
                     field_type=ApplicationFieldType.EMAIL, required=True),
    ApplicationField(field_id="phone", label="Phone number",
                     field_type=ApplicationFieldType.PHONE, required=True),
    ApplicationField(field_id="years_python",
                     label="How many years of Python experience do you have?",
                     field_type=ApplicationFieldType.SELECT, required=True,
                     options=["0-2", "3-5", "5+"]),
    ApplicationField(field_id="why_us",
                     label="Why do you want to work at Acme Fintech?",
                     field_type=ApplicationFieldType.TEXTAREA),
    ApplicationField(field_id="salary", label="Expected monthly salary (USD)",
                     field_type=ApplicationFieldType.TEXT, required=True),
    ApplicationField(field_id="work_auth",
                     label="Are you authorized to work in Kenya?",
                     field_type=ApplicationFieldType.BOOLEAN, required=True),
]

# A correct Application Assistant output for SAMPLE_FIELDS.
SAMPLE_APPLICATION = ApplicationPreparation(
    company_name="Acme Fintech Ltd",
    job_title="Senior AI Engineer",
    answers=[
        ApplicationAnswer(field_id="full_name", answer="MASU MUHINDO JOSEPH",
                          confidence=1.0, source="candidate.full_name"),
        ApplicationAnswer(field_id="email", answer="masu@example.com",
                          confidence=1.0, source="candidate.email"),
        ApplicationAnswer(field_id="phone", answer="+256 700 000000",
                          confidence=1.0, source="candidate.phone"),
        ApplicationAnswer(field_id="years_python", answer=None,
                          requires_user_input=True,
                          explanation="Exact years of Python are not stated."),
        ApplicationAnswer(field_id="why_us",
                          answer="My payments work at Shwary aligns with "
                                 "Acme's East African payments platform.",
                          confidence=0.5, source="work_experience"),
        ApplicationAnswer(field_id="salary", answer=None,
                          requires_user_input=True,
                          explanation="Salary expectations not provided."),
        ApplicationAnswer(field_id="work_auth", answer=None,
                          requires_user_input=True,
                          explanation="Work authorization not provided."),
    ],
    unanswered_fields=["years_python", "salary", "work_auth"],
    ready_for_review=True,
)
