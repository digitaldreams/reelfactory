"""Made-up reels for the tests of the detail page's storyboard and tabs: a brief, a voice, files."""

from detail_parts import EXPORT_PART, NOW, ROOT, VOICE_TAKE_PART, Reel, record
from factory_line import FACTS, FRONT

from reelfactory.adapters.fakes import FakeClock
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.reel_detail import collect_reel_detail
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.media import WordTiming
from reelfactory.domain.reel_detail import ReelDetail
from reelfactory.domain.spoken import SpokenLine, SpokenPiece

BANGLA = "কফি গাছ বড় হয় পাহাড়ে।"
TAIL = 0.3
THEME = ROOT / "profiles" / "sample" / "theme"


def brief_of(*scenes: str) -> str:
    """Brief text; each argument is the lines of one scene after its Line."""
    text = FRONT
    for number, extra in enumerate(scenes, start=1):
        text += f"## Scene {number}\n- Line: {BANGLA}\n{extra}\n\n"
    return text + FACTS


def reel_of(*scenes: str, tail: str = EXPORT_PART + VOICE_TAKE_PART) -> Reel:
    reel = Reel(tail)
    reel.brief_text = brief_of(*scenes)
    reel.write("brief.md", reel.brief_text)
    reel.job = Job(brief=read_brief(reel.brief_text))
    return reel


def timed_voice(number: int, end: float, take: bool = True) -> StationRecord:
    """A voice of one word that ends at `end`, its spoken line with a number in words."""
    line = SpokenLine(pieces=(SpokenPiece(written="১৪০", spoken="একশো চল্লিশ"),))
    return StationRecord(
        scene_number=number,
        station=Station.VOICE,
        result=f"voice/scene-{number}.wav",
        made_from={"file.voice_take": "x"} if take else {},
        word_timings=(WordTiming(word="একশো", start=0.0, end=end),),
        spoken_line=line,
    )


def picture(number: int) -> StationRecord:
    return record(number, Station.PICTURES, f"pictures/scene-{number}-1.png")


def add_files(reel: Reel, *names: str) -> None:
    for name in names:
        reel.write(name, "x")


def collect(reel: Reel) -> ReelDetail:
    """The detail of a reel as it is, without saving its made-up job first."""
    return collect_reel_detail("demo", reel.files, reel.store, FakeClock(NOW))


PLAIN = ("- Picture: A ship", "- Picture: A sea")
