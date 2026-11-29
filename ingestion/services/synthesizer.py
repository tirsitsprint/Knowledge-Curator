
import json
from typing import List, Literal

from pydantic import BaseModel, Field
from openai import OpenAI
from django.conf import settings


# Defines the expected structure of an AI-generated lesson.
class CurriculumOutputSchema(BaseModel):
    concept_title: str = Field(
        description="A clear and meaningful lesson title"
    )

    difficulty_level: Literal[
        "Beginner",
        "Intermediate",
        "Advanced"
    ]

    core_insight: str = Field(
        description="A simple explanation of the main concept"
    )

    takeaway_points: List[str] = Field(
        description="Exactly three important learning points",
        min_length=3,
        max_length=3
    )

    practical_exercise: str = Field(
        description="A practical exercise suitable for the learner's level"
    )

    suggested_tags: str = Field(
        description="Three or four relevant hashtags"
    )


# Contains the teaching instructions given to the AI.
SYSTEM_PROMPT = """
You are Knowledge Curator, an expert technical educator.

YOUR MISSION:
Transform technical articles into clear, useful lessons
that students can understand and apply.

ENGLISH LEVEL:
- Use simple, everyday English.
- Prefer short and clear sentences.
- Explain technical words when they first appear.
- Avoid unnecessary academic vocabulary.
- Never assume the learner already knows the topic.

DIFFICULTY LEVEL:
Choose exactly one level:

Beginner:
No previous knowledge is required.
Explain basic terms and use everyday examples.

Intermediate:
Assume basic knowledge.
Explain how concepts work and how they connect.

Advanced:
Explain deeper technical details, design decisions,
limitations, and advanced applications.

TEACHING METHOD:
- Explain WHAT the concept is first.
- Explain WHY it is important.
- Explain HOW it works.
- Use practical examples where useful.
- Keep the explanation technically accurate.
- Do not invent facts.
- Make the lesson easy to follow.

LESSON STRUCTURE:
1. A short and meaningful title.
2. A clear explanation of the main concept.
3. Exactly three important takeaway points.
4. One practical exercise matching the difficulty level.
5. Three or four relevant hashtags.

OUTPUT RULES:
Return only valid JSON.
Include all required schema fields.
Use exactly one difficulty level:
Beginner, Intermediate, or Advanced.
"""


class PedagogicalSynthesizer:

    def __init__(self):
        # Connects to Google's Gemini API through its OpenAI-compatible endpoint.
        self.client = OpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL
        )


    def distill_to_curriculum(
        self,
        title: str,
        full_text: str
    ) -> CurriculumOutputSchema:

        # Prepare the article for the AI.
        prompt = f"""
        Create a structured educational lesson from this article.

        ARTICLE TITLE:
        {title}

        ARTICLE CONTENT:
        {full_text[:4500]}
        """

        # Ask Gemini to generate a JSON lesson.
        response = self.client.chat.completions.create(
            model="gemini-3.8-flash",
            response_format={"type": "json_object"},
            temperature=0.2,
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )

     
        # Convert Gemini's JSON response into Python data.
        parsed = json.loads(
            response.choices[0].message.content
        )

        # Translate Gemini's field names into our application schema.
        normalized = {
            "concept_title": parsed.get("title", ""),
            "difficulty_level": parsed.get("difficulty", "Beginner"),
            "core_insight": parsed.get("explanation", ""),
            "takeaway_points": parsed.get("takeaways", []),
            "practical_exercise": parsed.get("exercise", ""),
            "suggested_tags": " ".join(parsed.get("hashtags", [])),
        }

        # Ensure the difficulty matches our allowed choices.
        allowed_levels = ["Beginner", "Intermediate", "Advanced"]

        if normalized["difficulty_level"] not in allowed_levels:
            normalized["difficulty_level"] = "Beginner"

        # Validate the normalized lesson.
        return CurriculumOutputSchema(**normalized)
