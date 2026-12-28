import sys

from quizgecko.multimodal.audio import summarize_audio

if len(sys.argv) < 2:
    sys.exit("Usage: uv run python examples/01_multimodal/summarize_audio.py <audio file>")
path = sys.argv[1]

print(summarize_audio(path))
