"""Skill vocabulary with synonyms, so matching is not plain keyword equality."""
from __future__ import annotations

import re

# canonical skill -> aliases (lowercase)
SKILLS: dict[str, list[str]] = {
    "python": ["python", "python3"],
    "java": ["java"],
    "c++": ["c++", "cpp"],
    "c": [" c ", "c programming", "c language"],
    "javascript": ["javascript", "js", "es6"],
    "typescript": ["typescript", "ts"],
    "html/css": ["html", "css", "html5", "css3"],
    "react": ["react", "reactjs", "react.js"],
    "next.js": ["next.js", "nextjs"],
    "node.js": ["node", "nodejs", "node.js", "express"],
    "sql": ["sql", "mysql", "postgres", "postgresql", "sqlite"],
    "mongodb": ["mongodb", "mongo", "nosql"],
    "data analysis": ["data analysis", "data analytics", "analytics", "pandas", "excel"],
    "machine learning": ["machine learning", "ml", "scikit-learn", "sklearn"],
    "deep learning": ["deep learning", "neural network", "pytorch", "tensorflow", "keras"],
    "nlp": ["nlp", "natural language processing", "llm", "large language model"],
    "computer vision": ["computer vision", "opencv", "image processing"],
    "statistics": ["statistics", "statistical", "probability"],
    "data visualization": ["data visualization", "tableau", "power bi", "matplotlib", "dashboards"],
    "dsa": ["data structures", "algorithms", "dsa", "problem solving"],
    "git": ["git", "github", "version control"],
    "cloud": ["aws", "gcp", "google cloud", "azure", "cloud"],
    "docker": ["docker", "kubernetes", "containers"],
    "linux": ["linux", "unix", "bash", "shell scripting"],
    "ui/ux": ["ui/ux", "ui ux", "user experience", "user interface", "figma", "wireframe", "prototyping"],
    "flutter": ["flutter", "dart"],
    "android": ["android", "kotlin"],
    "arduino/iot": ["arduino", "iot", "embedded", "esp32", "raspberry pi"],
    "content writing": ["content writing", "copywriting", "creative writing", "blog"],
    "social media marketing": ["social media", "instagram", "digital marketing", "smm"],
    "seo": ["seo", "search engine optimization"],
    "communication": ["communication", "presentation", "public speaking"],
    "three.js": ["three.js", "threejs", "webgl"],
    "rest apis": ["rest api", "restful", "api development", "apis"],
}

ROLE_SYNONYMS = ["intern", "internship", "trainee", "apprentice", "summer analyst",
                 "summer associate", "co-op", "industrial training"]


def _has(text: str, alias: str) -> bool:
    if alias.startswith(" ") or alias.endswith(" "):
        return alias in f" {text} "
    return re.search(r"(?<![a-z0-9+#.])" + re.escape(alias) + r"(?![a-z0-9+#])", text) is not None


def extract_skills(text: str) -> list[str]:
    t = " " + (text or "").lower() + " "
    found = []
    for canon, aliases in SKILLS.items():
        if any(_has(t, a) for a in aliases):
            found.append(canon)
    return found


def canonicalize(skills: list[str]) -> list[str]:
    out = []
    for s in skills:
        s = s.strip().lower()
        if not s:
            continue
        hit = extract_skills(s)
        out += hit if hit else [s]
    return list(dict.fromkeys(out))
