from django.db import migrations


COURSES = (
    ("CERT-MED-01", "introduction-to-human-anatomy", "Introduction to Human Anatomy", "medicine", "certificate", "Learn the major body systems, organs, and basic anatomical terminology.", ""),
    ("CERT-MED-02", "first-aid-community-health", "First Aid and Community Health", "medicine", "certificate", "Build introductory skills in first response, prevention, and community wellbeing.", ""),
    ("CERT-LAW-01", "legal-foundations-civic-rights", "Legal Foundations and Civic Rights", "law", "certificate", "Explore basic legal concepts, civic responsibilities, and fundamental rights.", ""),
    ("CERT-CS-01", "computer-basics-digital-literacy", "Computer Basics and Digital Literacy", "computer_science", "certificate", "Get comfortable with computer systems, online tools, and safe digital practices.", ""),
    ("CERT-CS-02", "introduction-to-web-development", "Introduction to Web Development", "computer_science", "certificate", "Create a simple web page using foundational HTML, CSS, and programming concepts.", ""),
    ("DIP-MED-01", "clinical-medical-assisting", "Clinical Medical Assisting", "medicine", "diploma", "Study patient care workflows, clinical documentation, and foundational examination procedures.", ""),
    ("DIP-MED-02", "medical-laboratory-techniques", "Medical Laboratory Techniques", "medicine", "diploma", "Explore specimen handling, laboratory quality practices, and diagnostic testing principles.", ""),
    ("DIP-LAW-01", "paralegal-studies", "Paralegal Studies", "law", "diploma", "Develop practical skills in legal research, case preparation, and professional documentation.", ""),
    ("DIP-CS-01", "cybersecurity-operations", "Cybersecurity Operations", "computer_science", "diploma", "Learn security monitoring, threat analysis, and incident response fundamentals.", ""),
    ("DIP-CS-02", "full-stack-web-development", "Full-Stack Web Development", "computer_science", "diploma", "Build database-backed web applications using front-end and server-side technologies.", ""),
    ("DEG-MED-01", "advanced-clinical-practice-diagnostics", "Advanced Clinical Practice and Diagnostics", "medicine", "degree", "Study advanced assessment, diagnostic reasoning, and evidence-based clinical decision-making.", ""),
    ("DEG-MED-02", "public-health-epidemiology", "Public Health Epidemiology", "medicine", "degree", "Analyze population health data, disease patterns, and evidence-led public health interventions.", ""),
    ("DEG-MED-03", "health-informatics-artificial-intelligence", "Health Informatics and Artificial Intelligence", "medicine", "degree", "Examine health data systems and advanced computational approaches to clinical information.", ""),
    ("DEG-LAW-01", "constitutional-human-rights-law", "Constitutional and Human Rights Law", "law", "degree", "Analyze constitutional frameworks, rights protections, and complex legal interpretation.", ""),
    ("DEG-LAW-02", "criminal-justice-legal-practice", "Criminal Justice and Legal Practice", "law", "degree", "Explore criminal procedure, legal advocacy, and critical analysis of justice systems.", ""),
    ("DEG-CS-01", "artificial-intelligence-machine-learning", "Artificial Intelligence and Machine Learning", "computer_science", "degree", "Develop advanced foundations in machine learning, model evaluation, and intelligent systems.", ""),
    ("DEG-CS-02", "secure-software-cybersecurity-architecture", "Secure Software and Cybersecurity Architecture", "computer_science", "degree", "Design resilient software systems and assess security risks across complex architectures.", ""),
    ("OFFER-CS-01", "financial-technology-digital-banking", "Financial Technology and Digital Banking", "computer_science", "offer", "Explore digital financial services, payment systems, and technology in modern banking.", "ABSA"),
    ("OFFER-CS-02", "data-science-ai-social-impact", "Data Science and AI for Social Impact", "computer_science", "offer", "Apply data science and responsible AI concepts to challenges in health, law, and society.", "Mastercard Foundation"),
)


def seed_courses(apps, schema_editor):
    Course = apps.get_model("myapp", "Course")
    Department = apps.get_model("myapp", "Department")
    Enrollment = apps.get_model("myapp", "Enrollment")

    departments = {
        "medicine": Department.objects.get_or_create(name="Medicine", code="MED")[0],
        "law": Department.objects.get_or_create(name="Law", code="LAW")[0],
        "computer_science": Department.objects.get_or_create(
            name="Computer Science", code="CS"
        )[0],
    }

    for code, slug, name, category, level, description, sponsor in COURSES:
        course, _ = Course.objects.update_or_create(
            code=code,
            defaults={
                "slug": slug,
                "name": name,
                "category": category,
                "level": level,
                "description": description,
                "department": departments[category],
                "sponsored_by": sponsor,
                "active": True,
            },
        )
        Enrollment.objects.filter(course__isnull=True, course_name=name).update(course=course)


class Migration(migrations.Migration):
    dependencies = [
        ("myapp", "0004_academicyear_course_department_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_courses, migrations.RunPython.noop),
    ]
