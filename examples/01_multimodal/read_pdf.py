import sys

from quizgecko.multimodal.document import read_document

path = sys.argv[1] if len(sys.argv) > 1 else "sample_data/pdfs/kubernetes-basics.pdf"

print(read_document(path))
