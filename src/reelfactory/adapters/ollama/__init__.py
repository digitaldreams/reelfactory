"""Adapters that talk to a local Ollama server: the phonon voice and the Molmo picture checker."""

from reelfactory.adapters.ollama.speech_synthesizer import PhononSpeechSynthesizer
from reelfactory.adapters.ollama.vision_model import MolmoVisionModel

__all__ = ["MolmoVisionModel", "PhononSpeechSynthesizer"]
