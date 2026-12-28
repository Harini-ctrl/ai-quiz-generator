import sys

from quizgecko.multimodal.audio import read_audio

if len(sys.argv) < 2:
    sys.exit("Usage: uv run python examples/01_multimodal/transcribe_audio.py <audio file>")
path = sys.argv[1]

# Each segment starts with its times, if the model gives them.
print(read_audio(path))
