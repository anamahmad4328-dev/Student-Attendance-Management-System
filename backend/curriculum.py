"""Subjects of every department (the "subject section" data).

THEORY subjects come from the Organizer app (Organizer.apk, package com.dhirunand.organizer):
  * CSE and IT share one list.
  * ECE has its own list for all 8 semesters.
  * EEE, ME and CE use the ECE first-year lists for semesters 1-2 and their own lists for 3-8.
  * AEIE, BCA, MCA and MBA are "coming soon" in the Organizer, so they start with no subjects.

LAB subjects are NOT in the Organizer. They are typical defaults so the subject section is not empty;
each HOD can add or remove labs to match the university syllabus (Subjects tab).
"""

DEFAULT_DEPARTMENTS = [
    ("CSE", "Computer Science & Engineering"),
    ("IT", "Information Technology"),
    ("ECE", "Electronics & Communication Engineering"),
    ("EEE", "Electrical & Electronics Engineering"),
    ("ME", "Mechanical Engineering"),
    ("CE", "Civil Engineering"),
    ("AEIE", "Applied Electronics & Instrumentation Engineering"),
    ("BCA", "Bachelor of Computer Application"),
    ("MCA", "Master of Computer Application"),
    ("MBA", "Master of Business Administration"),
]

# index 0 = semester 1 ... index 7 = semester 8
_CS_IT = [
    ["Physics-I", "Mathematics-IA", "Basic Electrical Engineering"],
    ["Chemistry-I", "Mathematics-IIA", "Programming for Problem Solving", "English"],
    ["Analog and Digital", "Data Structure", "Computer Organization", "Mathematics-III", "Economics"],
    ["Discrete Mathematics", "Computer Architecture", "Automata", "DAA", "Biology", "EVS"],
    ["Software Engineering", "Compiler Design", "Operating System", "OOPs", "Industrial Management", "AI", "Constitution of India"],
    ["DBMS", "Computer Networks", "Signals and Systems", "Human Computer Interaction", "Numerical Methods", "Research Methodology"],
    ["Cloud Computing", "Soft Computing", "Multimedia Research", "Project Management and Entrepreneurship", "Project-II", "Cyber Security", "Machine Learning"],
    ["Cryptography and Network Security", "Cyber Law and Security Policy", "Big Data Analysis", "E-Commerce and ERP", "Project-III"],
]

_ECE = [
    ["Chemistry-I", "Mathematics-IB", "Basic Electrical Engineering"],
    ["Physics-I", "Mathematics-IIB", "Programming for Problem Solving", "English"],
    ["Electronics Devices", "Digital System Design", "Signals and Systems", "Network Theory", "Data Structure", "Probability and Statistics"],
    ["Analog Communication", "Analog Electronics Circuits", "Microprocessor and MicroControllers", "DAA", "Numerical Methods", "Biology"],
    ["Electromagnetic Waves", "Computer Architecture", "Digital Communication and Stochastic Process", "Digital Signal Processing", "Program Elective I", "Open Elective I", "Effective Technical Communication"],
    ["Control System and Instrumentation", "Computer Network", "Program Elective II", "Open Elective II", "Economics"],
    ["Program Elective 3", "Program Elective 4", "Program Elective 5", "Open Elective 3", "Principals of Management"],
    ["Program Elective 6", "Program Elective 7", "Open Elective 4", "Open Elective 5"],
]

def _with_first_year(prefix_lists):
    return [_ECE[0], _ECE[1]] + prefix_lists

_EE = _with_first_year([
    ["Electric Circuit Theory", "Analog Electronics", "Electromagnetic field Theory", "Engineering Mechanics", "Mathematics-III", "Biology", "Indian Constitution"],
    ["Electric machine-I", "Digital Electronic", "Electrical and Electronics Measurement", "Thermal Power Engineering", "Values and Ethics in profession", "Environmental Science"],
    ["Electric machine-II", "Power System-I", "Control System", "Power Electronics"],
    ["Power System-II", "Microprocessor and microController"],
    ["Electrive Drive"],
    ["Utilization of Electric Power"],
])

_ME = _with_first_year([
    ["Mathematics-III", "Biology", "Basic Electronics Engineering", "Engineering Mechanics", "Thermodynamics", "Manufacturing Process"],
    ["Materials Engineering", "Applied Thermodynamics", "Fluid Mechanics and Fluid Machines", "Strength of Materials", "Metrology and Instrumentation"],
    ["Heat Transfer", "Solid Mechanics", "Kinematics and Theory of Machines", "Effective Technical Communication", "Essence of Indian Knowledge Tradition"],
    ["Manufacturing Technology", "Design of Machine Elements", "Elective-I", "Elective-II", "Operations Research", "Constitution of India"],
    ["Advanced Manufacturing Technology", "Elective-III", "Elective-IV", "Open Elective-I", "Economics"],
    ["Elective V", "Elective VI", "Open Elective II", "Open Elective III"],
])

_CE = _with_first_year([
    ["Biology", "Engineering Mechanics", "Energy Science and Engineering", "Mathematics-III", "Humanities-I", "Introduction to civil Engineering"],
    ["Intro to Fluid Mechanics", "Intro to Solid Mechanics", "Solid Mechanics-I", "Environmental Engineering-I", "Surveying and Geomatics", "Concrete Technology", "Civil Engineering-Societal and Global Impact", "Management-I"],
    ["Design of RC Structures", "Engineering Hydrology", "Structural Analysis-I", "Soil Mechanics-II", "Environmental Engineering-II", "Transportation Engineering", "Constitution of India"],
    ["Construction Engineering and Management", "Engineering Economics,Estimation and Costing", "Water Resources Engineering", "Design of Steel Structures", "Elective-I", "Elective-II", "Open Elective-I"],
    ["Open Elective-II", "Elective 3", "Elective 4", "Elective 5", "Elective 6", "Elective 7"],
    ["Professional, Practice, law and Ethics", "Elective 8", "Open Elective 3", "Open Elective 4"],
])

THEORY = {
    "CSE": _CS_IT,
    "IT": _CS_IT,
    "ECE": _ECE,
    "EEE": _EE,
    "ME": _ME,
    "CE": _CE,
}

# ----------------------------------------------------------------------------- default labs
_FIRST_YEAR_LAB_OF = {
    "Physics-I": "Physics Lab",
    "Chemistry-I": "Chemistry Lab",
    "Basic Electrical Engineering": "Basic Electrical Engineering Lab",
    "Programming for Problem Solving": "Programming for Problem Solving Lab",
    "English": "English Communication Lab",
}

# CSE: (common labs, {stream: labs}) per semester 3-8. Streams are the CSE sections.
_CSE_LABS = {
    3: (["Analog and Digital Electronics Lab", "Data Structures Lab", "Computer Organization Lab"],
        {"Core": ["Programming Practice Lab"], "AI": ["Python for AI Lab"], "CS": ["Linux & Shell Scripting Lab"],
         "DS": ["Python for Data Science Lab"], "AIML": ["Python for ML Lab"], "IoT": ["Sensors & Arduino Lab"]}),
    4: (["DAA Lab", "Computer Architecture Lab"],
        {"Core": ["Java Programming Lab"], "AI": ["AI Programming Lab"], "CS": ["Cyber Security Fundamentals Lab"],
         "DS": ["Statistics with R Lab"], "AIML": ["Data Analysis Lab"], "IoT": ["Microcontroller Lab"]}),
    5: (["Operating System Lab", "Compiler Design Lab", "Software Engineering Lab", "OOPS Lab"],
        {"Core": ["Web Technology Lab"], "AI": ["Artificial Intelligence Lab"], "CS": ["Network Security Lab"],
         "DS": ["Data Mining Lab"], "AIML": ["Machine Learning Lab"], "IoT": ["IoT Lab"]}),
    6: (["DBMS Lab", "Computer Networks Lab", "HCI Lab"],
        {"Core": ["Full Stack Development Lab"], "AI": ["Natural Language Processing Lab"], "CS": ["Ethical Hacking Lab"],
         "DS": ["Data Visualization Lab"], "AIML": ["Deep Learning Lab"], "IoT": ["Embedded Systems Lab"]}),
    7: (["Cloud Computing Lab", "Soft Computing Lab", "Project-II Work"],
        {"Core": ["Application Development Lab"], "AI": ["Computer Vision Lab"], "CS": ["Digital Forensics Lab"],
         "DS": ["Big Data Lab"], "AIML": ["Reinforcement Learning Lab"], "IoT": ["IoT Cloud Integration Lab"]}),
    8: (["Big Data Analysis Lab", "Cryptography and Network Security Lab", "Project-III Work"],
        {"Core": ["Advanced Software Lab"], "AI": ["Generative AI Lab"], "CS": ["Penetration Testing Lab"],
         "DS": ["Advanced Analytics Lab"], "AIML": ["MLOps Lab"], "IoT": ["Smart Systems Lab"]}),
}

_OTHER_LABS = {
    "ECE": {3: ["Electronics Devices Lab", "Digital System Design Lab", "Network Theory Lab"],
            4: ["Analog Communication Lab", "Analog Electronics Circuits Lab", "Microprocessor and MicroControllers Lab"],
            5: ["Digital Communication Lab", "Digital Signal Processing Lab"],
            6: ["Control System and Instrumentation Lab", "Computer Network Lab"]},
    "EEE": {3: ["Electric Circuit Theory Lab", "Analog Electronics Lab"],
            4: ["Electric Machine-I Lab", "Digital Electronics Lab", "Electrical and Electronics Measurement Lab"],
            5: ["Electric Machine-II Lab", "Power System-I Lab", "Control System Lab", "Power Electronics Lab"],
            6: ["Power System-II Lab", "Microprocessor and microController Lab"],
            7: ["Electric Drive Lab"]},
    "ME": {3: ["Engineering Mechanics Lab", "Thermodynamics Lab", "Manufacturing Process Lab"],
           4: ["Materials Engineering Lab", "Fluid Mechanics and Fluid Machines Lab", "Strength of Materials Lab",
               "Metrology and Instrumentation Lab"],
           5: ["Heat Transfer Lab", "Kinematics and Theory of Machines Lab"],
           6: ["Manufacturing Technology Lab", "Design of Machine Elements Lab"],
           7: ["Advanced Manufacturing Technology Lab"]},
    "CE": {3: ["Engineering Mechanics Lab"],
           4: ["Fluid Mechanics Lab", "Solid Mechanics Lab", "Surveying and Geomatics Lab", "Concrete Technology Lab"],
           5: ["Soil Mechanics Lab", "Environmental Engineering Lab", "Transportation Engineering Lab"],
           6: ["Water Resources Engineering Lab"]},
}


def default_subjects(dept):
    """Return [(semester, kind, name, stream)] seeded for a department. Empty for unknown departments."""
    rows = []
    theory = THEORY.get(dept)
    if not theory:
        return rows
    for sem, names in enumerate(theory, start=1):
        for name in names:
            rows.append((sem, "Theory", name, None))
    # first-year labs follow the first-year theory subjects of the department
    for sem in (1, 2):
        for name in theory[sem - 1]:
            lab = _FIRST_YEAR_LAB_OF.get(name)
            if lab:
                rows.append((sem, "Lab", lab, None))
    rows.append((1, "Lab", "Engineering Graphics Lab", None))
    rows.append((2, "Lab", "Workshop Practice Lab", None))
    if dept == "CSE":
        for sem, (common, streams) in _CSE_LABS.items():
            rows += [(sem, "Lab", n, None) for n in common]
            for stream, labs in streams.items():
                rows += [(sem, "Lab", n, stream) for n in labs]
    elif dept == "IT":
        for sem, (common, _streams) in _CSE_LABS.items():
            rows += [(sem, "Lab", n, None) for n in common]
    else:
        for sem, labs in _OTHER_LABS.get(dept, {}).items():
            rows += [(sem, "Lab", n, None) for n in labs]
    return rows
