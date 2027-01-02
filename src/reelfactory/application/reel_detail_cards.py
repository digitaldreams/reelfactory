"""The storyboard of a reel's detail page: one card per scene (S1 to S4, D13, D22, D25).

Like the rest of the page it only reads, and it decides everything the page says: how a picture
stands (made, supplied, not painted yet, a file that is missing or gone), which text is spoken,
where a scene starts, and the one sentence for a whole part that has nothing yet (D15).
The cards come from the brief the job holds, else from `brief.md`, so a reel never built has a
full storyboard and a brief that changed since the build never mixes its new scenes in.
"""

from reelfactory.application.reel_detail_files import FileFinder, flag_views
from reelfactory.application.reel_facts import (
    ReelFacts,
    check_command,
    make_command,
    video_older_than_voice,
)
from reelfactory.application.timeline import scene_length
from reelfactory.application.voice_take import is_cut_from_take
from reelfactory.domain.art_review import ArtReview
from reelfactory.domain.brief import Scene, TimedItem, Transition
from reelfactory.domain.job import (
    Job,
    PictureAnswer,
    PictureOption,
    Station,
    StationRecord,
    WeakResultFlag,
)
from reelfactory.domain.reel_detail_tabs import (
    AnswerView,
    AnswerWord,
    CardPicture,
    CardVoice,
    ChangeView,
    EmptyNote,
    FixView,
    OptionView,
    PictureState,
    SceneField,
    Storyboard,
    StoryCard,
    VoiceSource,
)


def storyboard(facts: ReelFacts, finder: FileFinder) -> Storyboard:
    """The cards, the build's video for the player, and the part said once for the whole tab."""
    brief = facts.named_by
    if brief is None:
        return Storyboard(
            cards=(),
            video=None,
            can_jump=False,
            empty=EmptyNote(
                sentence="There are no scenes to show: brief.md cannot be read.",
                command=check_command(facts),
            ),
        )
    times = _scene_times(facts)
    video = None if facts.build is None else finder.generated(facts.build)
    take = facts.voice_take
    cards = tuple(
        _card(facts.job, finder, scene, times, has_take=take is not None) for scene in brief.scenes
    )
    return Storyboard(
        cards=cards,
        video=video,
        can_jump=times is not None and video is not None and video.is_there,
        take=None if take is None else finder.generated(take.file),
        pictures_note=_pictures_note(facts, brief.scenes),
        voice_note=_voice_note(facts, brief.scenes),
        note=_cards_note(facts),
    )


def fixes_of(job: Job | None, number: int | None) -> tuple[FixView, ...]:
    """The review's fixes for one scene; with no number, every fix."""
    review = art_review_of(job)
    if review is None:
        return ()
    return tuple(
        FixView(where=fix.where(), scene_number=fix.scene, problem=fix.problem, fix=fix.fix)
        for fix in review.fixes
        if number is None or fix.scene == number
    )


def art_review_of(job: Job | None) -> ArtReview | None:
    record = None if job is None else job.record_for(None, Station.REVIEW)
    return None if record is None else record.art_review


# --- the part said once for the tab ---


def _pictures_note(facts: ReelFacts, scenes: tuple[Scene, ...]) -> EmptyNote | None:
    job = facts.job
    if job is not None and any(job.record_for(s.number, Station.PICTURES) for s in scenes):
        return None
    if all(scene.image is not None for scene in scenes):
        return None
    return EmptyNote(
        sentence="No pictures are made yet: the build makes them.",
        command=f"uv run reel make --pictures-only videos/{facts.video_id}/brief.md",
    )


def _voice_note(facts: ReelFacts, scenes: tuple[Scene, ...]) -> EmptyNote | None:
    job = facts.job
    if job is not None and any(job.record_for(s.number, Station.VOICE) for s in scenes):
        return None
    return EmptyNote(
        sentence="No voice is made yet: the build makes it.", command=make_command(facts)
    )


def _cards_note(facts: ReelFacts) -> str | None:
    """S3: one sentence when the cards are not the scenes of `brief.md` as it is now."""
    if facts.job is not None and facts.current is None:
        return "brief.md cannot be read, so these cards show what the last build used."
    if facts.out_of_date:
        return "brief.md has changed since the last build: these cards show what that build used."
    return None


# --- the times ---


def _scene_times(facts: ReelFacts) -> dict[int, tuple[float, float]] | None:
    """D13: each scene's start and seconds, or None when they cannot be told.

    Every scene of the job needs a voice with word timings, and the profile must be readable
    for its tail. The length is the video's own rule, so the times add up as in the video. A video
    made from an older voice than the records now hold has no times (D16): they would not fit it.
    """
    job, profile = facts.job, facts.profile
    if job is None or profile is None or video_older_than_voice(facts):
        return None
    tail = profile.settings.timing.scene_tail_seconds
    times: dict[int, tuple[float, float]] = {}
    start = 0.0
    for scene in job.brief.scenes:
        voice = job.record_for(scene.number, Station.VOICE)
        if voice is None or not voice.word_timings:
            return None
        length = scene_length(voice, tail)
        times[scene.number] = (start, length)
        start += length
    return times


# --- one card ---


def _card(
    job: Job | None,
    finder: FileFinder,
    scene: Scene,
    times: dict[int, tuple[float, float]] | None,
    has_take: bool,
) -> StoryCard:
    start, seconds = (None, None) if times is None else times[scene.number]
    voice = None if job is None else job.record_for(scene.number, Station.VOICE)
    return StoryCard(
        number=scene.number,
        picture=_card_picture(job, finder, scene),
        line=scene.line,
        spoken_text=_spoken_when_different(scene, voice),
        fields=_other_fields(scene),
        voice=None if voice is None else _card_voice(finder, voice, has_take),
        start=start,
        seconds=seconds,
        flags=flag_views(_flags_of_scene(job, scene.number)),
        fixes=fixes_of(job, scene.number),
    )


def _flags_of_scene(job: Job | None, number: int) -> tuple[WeakResultFlag, ...]:
    if job is None:
        return ()
    return tuple(flag for flag in job.flags if flag.scene_number == number)


def _spoken_when_different(scene: Scene, voice: StationRecord | None) -> str | None:
    """D22: the spoken text only when it is not the same text as the line, as written."""
    if voice is None or voice.spoken_text is None:
        return None
    if voice.spoken_text.strip() == scene.line.strip():
        return None
    return voice.spoken_text


def _card_voice(finder: FileFinder, voice: StationRecord, has_take: bool) -> CardVoice:
    """D6: take or draft is told only on a page that has a `[voice_take]`."""
    source = None
    if has_take:
        source = VoiceSource.TAKE if is_cut_from_take(voice) else VoiceSource.DRAFT
    spoken = voice.word_timings[-1].end if voice.word_timings else None
    return CardVoice(file=finder.generated(voice.result), source=source, seconds=spoken)


# --- the picture of a card ---


def _card_picture(job: Job | None, finder: FileFinder, scene: Scene) -> CardPicture:
    pictures = None if job is None else job.record_for(scene.number, Station.PICTURES)
    changes = None if job is None else job.record_for(scene.number, Station.CHANGES)
    if scene.image is not None:
        file = finder.supplied(scene.image)
        state = PictureState.SUPPLIED if file.is_there else PictureState.SUPPLIED_MISSING
    elif pictures is None:
        file, state = None, PictureState.NOT_PAINTED
    else:
        file = finder.generated(pictures.result)
        state = PictureState.MADE if file.is_there else PictureState.MADE_GONE
    return CardPicture(
        state=state,
        file=file,
        prompt=scene.picture,
        backup=scene.backup,
        changes=_change_views(finder, scene, changes),
        options=_option_views(finder, pictures, changes),
    )


def _change_views(
    finder: FileFinder, scene: Scene, changes: StationRecord | None
) -> tuple[ChangeView, ...]:
    """Each change with its picture in order; one the Changes station has not painted has none."""
    painted = () if changes is None else changes.changed_pictures
    return tuple(
        ChangeView(
            number=number,
            description=_with_cue(change.text, change),
            picture=finder.generated(painted[number - 1]) if number <= len(painted) else None,
        )
        for number, change in enumerate(scene.changes, start=1)
    )


def _option_views(
    finder: FileFinder, pictures: StationRecord | None, changes: StationRecord | None
) -> tuple[OptionView, ...]:
    records = [record for record in (pictures, changes) if record is not None]
    used = {record.result for record in records}
    used.update(name for record in records for name in record.changed_pictures)
    return tuple(
        _option_view(finder, option, option.file in used)
        for record in records
        for option in record.picture_options
    )


def _option_view(finder: FileFinder, option: PictureOption, chosen: bool) -> OptionView:
    return OptionView(
        picture=finder.generated(option.file),
        description=option.from_description,
        painted=option.painted,
        passed=option.passed,
        chosen=chosen,
        answers=tuple(_answer_view(answer) for answer in option.answers),
    )


def _answer_view(answer: PictureAnswer) -> AnswerView:
    """`answer` is True for the good answer and None when the checker gave none (README 78)."""
    if answer.answer is None:
        word = AnswerWord.NO_ANSWER
    elif answer.answer:
        word = AnswerWord.GOOD
    else:
        word = AnswerWord.NOT_GOOD
    return AnswerView(question=answer.question, kind=answer.kind, answer=word)


# --- the other fields of a card ---


def _other_fields(scene: Scene) -> tuple[SceneField, ...]:
    """The scene's lines in the brief's own words, except those a card shows in their own part.

    The line, the picture and backup descriptions, the image and the changes are not here.
    """
    pairs: list[tuple[str, str | None]] = [
        ("Mood", scene.mood),
        *(("Must show", question) for question in scene.must_show),
        ("Camera", scene.camera),
        ("Motion", scene.motion),
        *(("Text", _with_cue(label.text, label)) for label in scene.labels),
        *(("Sound", _with_cue(sound.text, sound)) for sound in scene.sounds),
        ("Traveller", scene.traveller),
        *(("Stop", _with_cue(f"{s.text} ({s.x}, {s.y})", s)) for s in scene.stops),
        *(("Effect", _with_cue(effect.text, effect)) for effect in scene.effects),
        ("Transition", None if scene.transition is Transition.CUT else scene.transition.value),
    ]
    return tuple(SceneField(name=name, text=text) for name, text in pairs if text is not None)


def _with_cue(text: str, item: TimedItem) -> str:
    """The text with its cue written as in the brief: `@ word` or `@ 0.2s`."""
    if item.cue_word is not None:
        return f"{text} @ {item.cue_word}"
    if item.cue_seconds is not None:
        return f"{text} @ {item.cue_seconds:g}s"
    return text
