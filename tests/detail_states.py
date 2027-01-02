"""Every state of a reel the detail page must draw: one made-up reel each."""

import json
from collections.abc import Callable

from detail_parts import (
    BUILD,
    EXPORT_PART,
    FOLDER,
    ROOT,
    VOICE_TAKE_PART,
    Reel,
    finished_reel,
    flagged,
    record,
)
from export_parts import POST
from factory_line import FACTS, FRONT

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.domain.art_review import ArtReview, ReviewFix
from reelfactory.domain.job import (
    Job,
    PictureAnswer,
    PictureDescription,
    PictureOption,
    Station,
    StationRecord,
    WeakResultFlag,
)
from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.domain.post import Destination
from reelfactory.domain.reel_detail import ReelDetail

BANGLA = 'কফি গাছ বড় হয় পাহাড়ে। <b>2028</b> & "quotes"'
BROKEN = "[{broken"
PROFILE = ROOT / "profiles" / "sample" / "settings.toml"


def reel_with_scenes(*extras: str) -> Reel:
    """A reel whose scenes have a Bangla line and the extra lines given, with the full settings."""
    reel = Reel(EXPORT_PART + VOICE_TAKE_PART)
    text = FRONT
    for number, extra in enumerate(extras, start=1):
        text += f"## Scene {number}\n- Line: {BANGLA}\n{extra}\n\n"
    reel.brief_text = text + FACTS
    reel.write("brief.md", reel.brief_text)
    reel.job = Job(brief=read_brief(reel.brief_text))
    return reel


def picture_record(number: int, result: str) -> StationRecord:
    return record(number, Station.PICTURES, result)


def never_built() -> Reel:
    return Reel()


def stopped_after_the_voice() -> Reel:
    reel = Reel(EXPORT_PART + VOICE_TAKE_PART)
    reel.make_until("voice")
    return reel


def finished_with_flags_and_a_draft_voice() -> Reel:
    reel = finished_reel(take=False)
    weak_render = reel.render(BUILD).model_copy(
        update={"flags": (WeakResultFlag(scene_number=None, station=Station.RENDER, what="weak"),)}
    )
    reel.add(weak_render, flagged(Station.CHECK))
    return reel


def finished_with_a_real_take() -> Reel:
    reel = finished_reel()
    reel.write(BUILD, "video")
    reel.write("input/voice.mp3", "take")
    return reel


def supplied_pictures() -> Reel:
    reel = reel_with_scenes("- Image: ship #1.png", "- Picture: A sea")
    reel.add(picture_record(1, "ship #1.png"), picture_record(2, "pictures/scene-2-1.png"))
    reel.write("ship #1.png", "x")
    return reel


def changing_scene() -> Reel:
    reel = reel_with_scenes(
        "- Picture: A ship\n- Change: The lamp is lit @ কফি\n- Change: The lamp is out",
        "- Picture: A sea",
    )
    option = PictureOption(
        file="pictures/scene-1-1.png",
        from_description=PictureDescription.MAIN,
        painted=True,
        passed=True,
        answers=(
            PictureAnswer(question="Is it a ship?", kind=QuestionKind.CHECK, answer=True),
            PictureAnswer(question="Is there text?", kind=QuestionKind.CHECK, answer=False),
            PictureAnswer(question="Is it old?", kind=QuestionKind.FACT, answer=None),
        ),
    )
    skipped = PictureOption(
        file="pictures/scene-1-2.png", from_description=PictureDescription.BACKUP, painted=False
    )
    flag = WeakResultFlag(scene_number=1, station=Station.CHANGES, what="same picture")
    reel.add(
        picture_record(1, "pictures/scene-1-1.png").model_copy(
            update={"picture_options": (option, skipped)}
        ),
        StationRecord(
            scene_number=1,
            station=Station.CHANGES,
            result="pictures/scene-1-c2.png",
            changed_pictures=("pictures/scene-1-c1.png", "pictures/scene-1-c2.png"),
            flags=(flag,),
        ),
        picture_record(2, "pictures/scene-2-1.png"),
    )
    reel.write("pictures/scene-1-1.png", "x")
    reel.write("pictures/scene-1-c1.png", "x")
    return reel


def reviewed(overall: float, part: float) -> Reel:
    reel = finished_reel()
    names = load_profile_named_by_brief(reel.job.brief, reel.files).settings.review.parts
    review = ArtReview(
        scores={name: part for name in names},
        overall=overall,
        best="the <light>",
        fixes=(ReviewFix(time="0:02", problem="flat", fix="add depth"),),
    )
    reel.add(
        reel.render("output/demo-2.mp4"),
        StationRecord(
            station=Station.REVIEW, result="output/demo-2-review.json", art_review=review
        ),
    )
    reel.write("output/demo-2.mp4", "video")
    reel.write("output/demo-2-review-sheet.png", "x")
    return reel


def sent_to_one_place() -> Reel:
    reel = finished_reel()
    reel.write("post.toml", POST)
    reel.sent_to(Destination.YOUTUBE)
    return reel


def sent_to_both_places_with_numbers() -> Reel:
    reel = finished_reel()
    reel.write("post.toml", POST)
    reel.sent_to(Destination.YOUTUBE, Destination.FACEBOOK)
    records = json.loads(reel.files.files[FOLDER / "exports.json"])
    records[1]["scheduled_for"] = "2026-12-30T08:00:00+00:00"
    records[1]["link"] = "javascript:alert(1)"
    reel.write("exports.json", json.dumps(records))
    numbers = [
        {
            "place": "youtube",
            "video_id": "x",
            "day": "2026-12-28",
            "read_at": "2026-12-28T10:00:00+00:00",
            "state": "public",
            "numbers": {"views": 5, "likes": 0, "average_watch_seconds": None},
        }
    ]
    reel.write("insights.json", json.dumps(numbers))
    return reel


def out_of_date() -> Reel:
    reel = finished_reel()
    reel.write("brief.md", reel.brief_text.replace("One two three.", "Changed words here."))
    return reel


def video_older_than_its_voice() -> Reel:
    reel = finished_reel()
    reel.add(reel.voice(1, take=False))
    return reel


def without_voice_take_or_export() -> Reel:
    return finished_reel("")


def unreadable_profile() -> Reel:
    reel = finished_reel()
    reel.files.files[PROFILE] = b"not = [valid"
    return reel


def unreadable_brief() -> Reel:
    reel = finished_reel()
    reel.write("brief.md", "nothing useful")
    return reel


def broken_post_file() -> Reel:
    reel = sent_to_both_places_with_numbers()
    reel.write("post.toml", BROKEN)
    return reel


def broken_exports_file() -> Reel:
    reel = sent_to_both_places_with_numbers()
    reel.write("exports.json", BROKEN)
    return reel


def broken_insights_file() -> Reel:
    reel = sent_to_both_places_with_numbers()
    reel.write("insights.json", BROKEN)
    return reel


def build_file_gone() -> Reel:
    return finished_reel()


REELS: dict[str, Callable[[], Reel]] = {
    "never built": never_built,
    "stopped after the voice": stopped_after_the_voice,
    "flags and a draft voice": finished_with_flags_and_a_draft_voice,
    "a real take": finished_with_a_real_take,
    "supplied pictures": supplied_pictures,
    "a changing scene": changing_scene,
    "review ready": lambda: reviewed(8.0, 7.0),
    "review not ready": lambda: reviewed(8.0, 4.0),
    "sent to one place": sent_to_one_place,
    "sent to both with numbers": sent_to_both_places_with_numbers,
    "out of date": out_of_date,
    "video older than its voice": video_older_than_its_voice,
    "no voice take or export": without_voice_take_or_export,
    "unreadable profile": unreadable_profile,
    "unreadable brief": unreadable_brief,
    "broken post.toml": broken_post_file,
    "broken exports.json": broken_exports_file,
    "broken insights.json": broken_insights_file,
    "build file gone": build_file_gone,
}


def detail_of(state: str) -> ReelDetail:
    return REELS[state]().detail()
