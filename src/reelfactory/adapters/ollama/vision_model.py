"""The Molmo vision model: answers yes/no questions about pictures, through Ollama (README 117).

Molmo is about half the size of Strata's model. It answers best when asked one short question at
a time, so every question is its own request. Its memory grows with every picture and only
unloading gives that back, so it is unloaded after every few pictures; loading again takes
about 3 seconds.

It cannot say which of two good paintings is nicer, so `rank` keeps the given order. A profile
that uses it sets `[pictures] rank_hook = false`, and then nothing asks for a ranking.

The profile's options (all optional):
- `url`, `model`: where Ollama listens and which model answers.
- `picture_size`: the longer side, in pixels, of the picture the model is shown.
- `context_tokens`: how much text and picture the model holds at once; more takes more memory.
- `pictures_per_load`: unload after this many pictures.
- `idle_seconds`: Ollama unloads the model by itself after this long without a question, so it
  is gone while the next pictures are painted.
- `timeout_seconds`: how long to wait for one answer, loading included.
- `ready_timeout_seconds`: how long the readiness check waits for each answer.
"""

import base64
import io
import json
import re
from collections.abc import Sequence
from pathlib import Path

from PIL import Image

from reelfactory.adapters.ollama.server import OllamaServer, full_name, listed, server_message
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.picture_questions import QuestionKind

# Temperature 0: the same picture and question give the same answer, so a check can be repeated.
TEMPERATURE = 0
LONGEST_REPLY_TOKENS = 20  # one word is asked for
JPEG_QUALITY = 90
# The last line is protocol, not taste: the engine needs the reply in this shape.
ANSWER_FORMAT = "Answer with one word: yes or no."


class MolmoVisionModel:
    """Looks at pictures with Molmo, one question at a time."""

    def __init__(
        self,
        url: str = "http://127.0.0.1:11434",
        model: str = "molmo3",
        picture_size: int = 768,
        context_tokens: int = 4096,
        pictures_per_load: int = 8,
        idle_seconds: int = 15,
        timeout_seconds: float = 180,
        ready_timeout_seconds: float = 10,
    ) -> None:
        for option, text in (("url", url), ("model", model)):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"option '{option}' must be text that is not empty")
        if not url.startswith(("http://", "https://")):
            raise ValueError("option 'url' must start with http:// or https://")
        for option, whole in (
            ("picture_size", picture_size),
            ("context_tokens", context_tokens),
            ("pictures_per_load", pictures_per_load),
            ("idle_seconds", idle_seconds),
        ):
            if not isinstance(whole, int) or isinstance(whole, bool) or whole < 1:
                raise ValueError(f"option '{option}' must be a whole number, 1 or more")
        for option, seconds in (
            ("timeout_seconds", timeout_seconds),
            ("ready_timeout_seconds", ready_timeout_seconds),
        ):
            if not isinstance(seconds, int | float) or isinstance(seconds, bool) or seconds <= 0:
                raise ValueError(f"option '{option}' must be a number above zero")
        self._ollama = OllamaServer(url.rstrip("/"), ready_timeout_seconds)
        self._model = model
        self._picture_size = picture_size
        self._context_tokens = context_tokens
        self._pictures_per_load = pictures_per_load
        self._idle_seconds = idle_seconds
        self._timeout_seconds = timeout_seconds
        self._ready_timeout_seconds = ready_timeout_seconds
        self._seen_since_load: set[Path] = set()

    def answer_yes_no(
        self,
        picture_path: Path,
        questions: Sequence[str],
        checking_prompt: str,
        description: str,
        kind: QuestionKind,
    ) -> tuple[bool, ...] | None:
        """One answer per question, in order; None when a reply is neither yes nor no (78)."""
        if not questions:
            return ()
        self._make_room_for(picture_path)
        picture = _small_jpeg(picture_path, self._picture_size)
        opening = [checking_prompt]
        if kind is QuestionKind.FACT:
            opening.append(
                f"The picture was made from this description, but it may be wrong: {description}"
            )
        answers: list[bool] = []
        for question in questions:
            answer = _yes_or_no(self._ask("\n".join([*opening, question, ANSWER_FORMAT]), picture))
            if answer is None:
                return None
            answers.append(answer)
        return tuple(answers)

    def rank(self, picture_paths: Sequence[Path], ranking_prompt: str) -> tuple[int, ...]:
        """The given order: this model cannot judge which painting is nicer (README 117)."""
        return tuple(range(len(picture_paths)))

    def check_ready(self) -> None:
        """Check Ollama is up and has the model. Nothing here loads it (decision 48)."""
        tags = self._ollama.ask_for_readiness("/api/tags", None)
        if full_name(self._model) not in listed(tags, "models", "name"):
            raise ToolNotReadyError(
                f"the model '{self._model}' is not installed in Ollama",
                f"install it: `ollama pull {self._model}`",
            )

    def release(self) -> None:
        """Unload the model now, when this run used it. Raises nothing.

        If Ollama cannot be reached, nothing of ours is loaded, so there is nothing to free.
        """
        if not self._seen_since_load:
            return
        self._seen_since_load.clear()
        payload = {"model": self._model, "messages": [], "keep_alive": 0}
        try:
            self._ollama.send("/api/chat", payload, self._ready_timeout_seconds)
        except ToolNotReadyError, TemporaryError:
            return

    def _make_room_for(self, picture_path: Path) -> None:
        """Unload first when this is a new picture and the model has seen enough of them."""
        is_new = picture_path not in self._seen_since_load
        if is_new and len(self._seen_since_load) >= self._pictures_per_load:
            self.release()
        self._seen_since_load.add(picture_path)

    def _ask(self, text: str, picture: str) -> str:
        """One request; the model's words, or nothing when the reply has none."""
        payload = {
            "model": self._model,
            "stream": False,
            "keep_alive": self._idle_seconds,
            "options": {
                "temperature": TEMPERATURE,
                "num_predict": LONGEST_REPLY_TOKENS,
                "num_ctx": self._context_tokens,
            },
            "messages": [{"role": "user", "content": text, "images": [picture]}],
        }
        status, body = self._ollama.send("/api/chat", payload, self._timeout_seconds)
        if status >= 500:
            raise TemporaryError(f"Ollama failed with status {status}: {server_message(body)}")
        if status != 200:
            raise ToolNotReadyError(
                f"Ollama refused the question with status {status}: {server_message(body)}",
                f"check the model: `ollama show {self._model}`",
            )
        try:
            words = json.loads(body)["message"]["content"]
        except ValueError, KeyError, TypeError:
            return ""
        return words if isinstance(words, str) else ""


def _small_jpeg(path: Path, longer_side: int) -> str:
    """The picture shrunk so its longer side is `longer_side`, as base64 text."""
    with Image.open(path) as opened:
        picture = opened.convert("RGB")
    picture.thumbnail((longer_side, longer_side))
    jpeg = io.BytesIO()
    picture.save(jpeg, format="JPEG", quality=JPEG_QUALITY)
    return base64.b64encode(jpeg.getvalue()).decode("ascii")


def _yes_or_no(reply: str) -> bool | None:
    """The first yes or no in the reply; None when there is neither."""
    found = re.search(r"\b(yes|no)\b", reply.lower())
    return None if found is None else found[1] == "yes"
