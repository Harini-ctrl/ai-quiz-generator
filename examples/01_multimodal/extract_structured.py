import sys

from quizgecko.multimodal.document import read_document
from quizgecko.multimodal.structured import extract_structured

path = sys.argv[1] if len(sys.argv) > 1 else "sample_data/pdfs/kubernetes-basics.pdf"

document = read_document(path)
result = extract_structured(document.content)

print(result.model_dump_json(indent=2))
