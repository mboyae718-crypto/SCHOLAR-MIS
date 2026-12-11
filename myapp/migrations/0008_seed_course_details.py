from django.db import migrations


DETAILS = (
    ("introduction-to-human-anatomy", "Free", [
        "Anatomical terms and body orientation",
        "Skeletal and muscular systems",
        "Nervous, cardiovascular, and respiratory systems",
        "Digestive, endocrine, and urinary systems",
    ]),
    ("first-aid-community-health", "Free", [
        "Personal safety and emergency response principles",
        "Recognizing common urgent health situations",
        "First-aid kit use and basic response planning",
        "Community health promotion and prevention",
    ]),
    ("legal-foundations-civic-rights", "Free", [
        "Sources and basic principles of law",
        "Constitutional rights and civic responsibilities",
        "Courts and the justice system",
        "Legal research and everyday case studies",
    ]),
    ("computer-basics-digital-literacy", "Free", [
        "Computer hardware and operating systems",
        "Files, documents, and productivity tools",
        "Internet use and online collaboration",
        "Digital privacy and safe computing",
    ]),
    ("introduction-to-web-development", "Free", [
        "HTML structure and accessible content",
        "CSS styling and responsive layouts",
        "JavaScript fundamentals and page interaction",
        "Build, test, and publish a small website",
    ]),
    ("clinical-medical-assisting", "$110", [
        "Patient communication and professional conduct",
        "Clinical records and care workflows",
        "Vital signs and examination preparation",
        "Infection prevention and patient safety",
    ]),
    ("medical-laboratory-techniques", "$120", [
        "Laboratory safety and ethical practice",
        "Specimen collection, handling, and processing",
        "Quality assurance and result documentation",
        "Core diagnostic testing principles",
    ]),
    ("paralegal-studies", "$100", [
        "Legal research methods and source evaluation",
        "Case files and document preparation",
        "Court processes and client communication",
        "Confidentiality and professional ethics",
    ]),
    ("cybersecurity-operations", "$120", [
        "Network security and defensive controls",
        "Security logs and threat monitoring",
        "Incident triage and response planning",
        "Risk reporting and security operations",
    ]),
    ("full-stack-web-development", "$90", [
        "Front-end application structure and interfaces",
        "Server-side programming and API design",
        "Relational data and application integration",
        "Testing, deployment, and maintenance",
    ]),
    ("advanced-clinical-practice-diagnostics", "Degree", [
        "Advanced patient assessment frameworks",
        "Diagnostic reasoning and evidence appraisal",
        "Integrated care planning and referral",
        "Clinical quality, safety, and outcomes",
    ]),
    ("public-health-epidemiology", "Degree", [
        "Epidemiological study design and measures",
        "Biostatistics and population data analysis",
        "Disease surveillance and outbreak investigation",
        "Evaluation of public health programs",
    ]),
    ("health-informatics-artificial-intelligence", "Degree", [
        "Health information standards and architecture",
        "Clinical records and data governance",
        "Applied analytics and machine learning in health",
        "Responsible AI and health technology evaluation",
    ]),
    ("constitutional-human-rights-law", "Degree", [
        "Constitutional structures and separation of powers",
        "Rights protections and limitations",
        "Judicial review and constitutional remedies",
        "Comparative case analysis and legal argument",
    ]),
    ("criminal-justice-legal-practice", "Degree", [
        "Criminal law and procedural frameworks",
        "Evidence, disclosure, and case analysis",
        "Advocacy and courtroom practice",
        "Justice systems, ethics, and reform",
    ]),
    ("artificial-intelligence-machine-learning", "Degree", [
        "Statistical learning and optimization",
        "Supervised and unsupervised methods",
        "Neural networks and deep learning",
        "Model evaluation, fairness, and deployment",
    ]),
    ("secure-software-cybersecurity-architecture", "Degree", [
        "Secure architecture and threat modeling",
        "Secure development lifecycle and code review",
        "Risk assessment and vulnerability management",
        "Resilience, incident readiness, and assurance",
    ]),
    ("financial-technology-digital-banking", "Sponsored", [
        "Digital banking platforms and architecture",
        "Payment systems and financial data flows",
        "Risk, compliance, and responsible innovation",
        "Designing secure customer experiences",
    ]),
    ("data-science-ai-social-impact", "Sponsored", [
        "Data collection, preparation, and quality",
        "Statistics and applied machine learning",
        "Responsible AI, privacy, and fairness",
        "Impact evaluation and communicating findings",
    ]),
)


def seed_details(apps, schema_editor):
    Course = apps.get_model("myapp", "Course")
    database = schema_editor.connection.alias
    for slug, price_label, modules in DETAILS:
        Course.objects.using(database).filter(slug=slug).update(
            price_label=price_label,
            modules=modules,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("myapp", "0007_course_modules_course_price_label"),
    ]

    operations = [
        migrations.RunPython(seed_details, migrations.RunPython.noop),
    ]
