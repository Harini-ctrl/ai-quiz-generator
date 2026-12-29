from quizgecko.generation.mind_map import MindMapContent, to_mermaid


def test_text_from_the_model_cannot_break_the_diagram():
    nasty = 'A "quote"] | (b) --> <b>\n`c` #1'
    subtopic = {"link": nasty, "emoji": "x", "name": nasty, "fact": nasty}
    topic = {"link": nasty, "emoji": "x", "name": nasty, "subtopics": [subtopic]}
    content = MindMapContent(title=nasty, topics=[topic])

    lines = to_mermaid(content).splitlines()

    assert len(lines) == 7
    labels = [part for line in lines for part in line.split('"')[1::2]]
    assert len(labels) == 6
    assert not any(c in label for label in labels for c in '"[]()|<>`')
