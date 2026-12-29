
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, ConfigDict, Field

from quizgecko.core.llm import get_structured_model
from quizgecko.generation.blueprint import LearningBlueprint


class MindMap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mermaid: str


# What the model fills in. It supplies only the words: code writes the Mermaid,
# because one bracket forgotten by the model would leave nothing to draw.
class SubtopicBranch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    link: str = Field(description="A one to three word verb phrase for the arrow")
    emoji: str
    name: str
    fact: str = Field(description="One short, concrete fact")


class TopicBranch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    link: str = Field(description="A one to three word verb phrase for the arrow")
    emoji: str
    name: str
    subtopics: list[SubtopicBranch]


class MindMapContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    topics: list[TopicBranch]


MIND_MAP_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Turn this outline into a mind map. Branch from the title to the topics "
            "and subtopics, and give each subtopic a short concrete fact from the "
            "outline. Label the arrows with short verb phrases and choose one fitting "
            "emoji for each topic and subtopic.",
        ),
        ("human", "{blueprint}"),
    ]
)

# One (fill, border) pair per topic, readable with white text on the dark page.
COLORS = [
    ("#1e3a5f", "#5cc8ff"),
    ("#3b2a63", "#c18bff"),
    ("#1f4a3a", "#5cffb5"),
    ("#5a3a1c", "#ffb547"),
    ("#5a2440", "#ff8fb8"),
    ("#4a4a1c", "#e6e05c"),
]


def generate_mind_map(blueprint: LearningBlueprint) -> MindMap:
    """Ask the model for the content, and draw it."""
    chain = MIND_MAP_PROMPT | get_structured_model(MindMapContent)
    content = chain.invoke({"blueprint": blueprint.model_dump_json()})
    return MindMap(mermaid=to_mermaid(content))


def to_mermaid(content: MindMapContent) -> str:
    lines = ["flowchart LR", f"root({_label(content.title)})"]
    lines.append("style root fill:#24310f,stroke:#b6f03c,color:#fff,stroke-width:3px")
    for t, topic in enumerate(content.topics):
        fill, border = COLORS[t % len(COLORS)]
        lines.append(f"classDef c{t} fill:{fill},stroke:{border},color:#fff")
        name = _label(f"{topic.emoji} {topic.name}")
        lines.append(f"root -->|{_label(topic.link)}| t{t}({name}):::c{t}")
        for s, subtopic in enumerate(topic.subtopics):
            node = f"t{t}s{s}"
            name = _label(f"{subtopic.emoji} {subtopic.name}")
            lines.append(f"t{t} -->|{_label(subtopic.link)}| {node}({name}):::c{t}")
            lines.append(f"{node} --> {node}f[{_label(subtopic.fact)}]:::c{t}")
    return "\n".join(lines)


def _label(text: str) -> str:
    """Quoted text in which nothing can be read as Mermaid, HTML or Markdown."""
    text = " ".join(text.split()) or "-"
    special = "#\"<>&`*_[](){}|\\"
    return '"' + "".join(f"#{ord(c)};" if c in special else c for c in text) + '"'
