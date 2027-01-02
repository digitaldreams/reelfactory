"""Reads a drawn page back with Python's own HTML reader, so a test sees tags, not substrings."""

from dataclasses import dataclass, field
from html.parser import HTMLParser


@dataclass
class Tag:
    name: str
    attrs: dict[str, str]
    text: str = ""

    @property
    def classes(self) -> list[str]:
        return self.attrs.get("class", "").split()


@dataclass
class ReadPage:
    tags: list[Tag] = field(default_factory=list)
    text: str = ""
    code: str = ""
    """The text of every `<style>` and `<script>`, kept apart from what a reader sees."""

    def all(self, name: str, css_class: str | None = None) -> list[Tag]:
        return [
            tag
            for tag in self.tags
            if tag.name == name and (css_class is None or css_class in tag.classes)
        ]

    def addresses(self) -> list[str]:
        """Every address a tag loads or links to, of `src` and `href`."""
        found = []
        for tag in self.tags:
            found.extend(tag.attrs[key] for key in ("src", "href") if key in tag.attrs)
        return found

    def attribute_values(self) -> list[tuple[Tag, str, str]]:
        """Every attribute of every tag, so no way to load from the internet is missed."""
        return [(tag, key, value) for tag in self.tags for key, value in tag.attrs.items()]


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.page = ReadPage()
        self._open: list[Tag] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        made = Tag(tag, {key: value or "" for key, value in attrs})
        self.page.tags.append(made)
        self._open.append(made)

    def handle_endtag(self, tag: str) -> None:
        while self._open:
            if self._open.pop().name == tag:
                return

    def handle_data(self, data: str) -> None:
        if self._open and self._open[-1].name in ("script", "style"):
            self.page.code += data
            return
        self.page.text += data
        for tag in self._open:
            tag.text += data


def read_page(html: str) -> ReadPage:
    reader = _Reader()
    reader.feed(html)
    return reader.page
