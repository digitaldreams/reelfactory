"""What is special to the picture-side fakes: make-nothing, the vision scripts, call records."""

from pathlib import Path

import pytest
from finish_parts import targets_of
from timeline_parts import entry_of, timeline_of

from reelfactory.adapters.fakes import (
    FakeImageGenerator,
    FakeMotionGenerator,
    FakeRenderer,
    FakeVideoFinisher,
    FakeVisionModel,
)
from reelfactory.adapters.fakes.fake_tool import Call
from reelfactory.domain.picture_questions import QuestionKind


def test_b94_groundwork_the_fake_image_generator_can_make_nothing(tmp_path: Path) -> None:
    """Groundwork only: the full proof of this behaviour comes in T1.9 or T1.10."""
    painter = FakeImageGenerator()
    painter.make_nothing_next(2)
    first, second, third = (tmp_path / f"{name}.png" for name in "abc")
    assert painter.generate("boat", "flat", first) is False
    assert painter.generate("boat", "flat", second) is False
    assert not first.exists()
    assert not second.exists()
    assert painter.generate("boat", "flat", third) is True
    assert third.is_file()


def test_the_fake_image_generator_records_everything_it_was_asked(tmp_path: Path) -> None:
    """Groundwork for B23: T1.9 checks that `calls` stays empty when a picture is supplied."""
    painter = FakeImageGenerator()
    output = tmp_path / "a.png"
    painter.generate("boat", "flat", output)
    assert painter.calls == [Call("generate", ("boat", "flat", output))]


def test_the_fake_vision_model_follows_its_yes_no_script(tmp_path: Path) -> None:
    vision = FakeVisionModel()
    picture = tmp_path / "a.png"
    vision.answer_for(picture, (True, False))
    assert vision.answer_yes_no(
        picture, ["one?", "two?"], "check", "a boat", QuestionKind.CHECK
    ) == (True, False)


def test_the_fake_vision_model_can_give_no_answer_for_a_picture(tmp_path: Path) -> None:
    """Decision 78: None is the checker saying it could not answer."""
    vision = FakeVisionModel()
    picture = tmp_path / "a.png"
    vision.no_answer_for(picture)
    assert (
        vision.answer_yes_no(picture, ["one?", "two?"], "check", "a boat", QuestionKind.CHECK)
        is None
    )


def test_the_fake_vision_model_says_yes_to_a_picture_without_a_script(tmp_path: Path) -> None:
    vision = FakeVisionModel()
    assert vision.answer_yes_no(
        tmp_path / "b.png", ["one?", "two?"], "check", "a boat", QuestionKind.CHECK
    ) == (True, True)


def test_the_fake_vision_model_refuses_a_script_of_the_wrong_length(tmp_path: Path) -> None:
    vision = FakeVisionModel()
    picture = tmp_path / "a.png"
    vision.answer_for(picture, (True,))
    with pytest.raises(ValueError, match="1 answers for 2 questions"):
        vision.answer_yes_no(picture, ["one?", "two?"], "check", "a boat", QuestionKind.CHECK)


def test_the_fake_vision_model_follows_its_ranking_script(tmp_path: Path) -> None:
    vision = FakeVisionModel()
    vision.rank_as((2, 0, 1))
    pictures = [tmp_path / f"{number}.png" for number in range(3)]
    assert vision.rank(pictures, "clearest") == (2, 0, 1)


def test_the_fake_vision_model_keeps_the_given_order_without_a_script(tmp_path: Path) -> None:
    pictures = [tmp_path / f"{number}.png" for number in range(3)]
    assert FakeVisionModel().rank(pictures, "clearest") == (0, 1, 2)


@pytest.mark.parametrize("script", [(0, 0, 1), (0, 1), (0, 1, 3)])
def test_the_fake_vision_model_refuses_a_ranking_that_is_not_one_of_each(
    tmp_path: Path, script: tuple[int, ...]
) -> None:
    vision = FakeVisionModel()
    vision.rank_as(script)
    pictures = [tmp_path / f"{number}.png" for number in range(3)]
    with pytest.raises(ValueError, match="not one of each"):
        vision.rank(pictures, "clearest")


def test_the_fake_vision_model_records_its_calls_in_order(tmp_path: Path) -> None:
    """The calls come back in the order they were made."""
    vision = FakeVisionModel()
    picture = tmp_path / "a.png"
    vision.answer_yes_no(picture, ["one?"], "check", "a boat", QuestionKind.CHECK)
    vision.rank([picture], "clearest")
    assert vision.calls == [
        Call("answer_yes_no", (picture, ("one?",), "check", "a boat", QuestionKind.CHECK)),
        Call("rank", ((picture,), "clearest")),
    ]


def test_the_fake_motion_generator_records_everything_it_was_asked(tmp_path: Path) -> None:
    motion = FakeMotionGenerator()
    picture, output = tmp_path / "a.png", tmp_path / "clip"
    picture.write_bytes(b"picture")
    motion.animate(picture, "zoom", output)
    assert motion.calls == [Call("animate", (picture, "zoom", output))]


def test_the_fake_clip_opens_on_the_still_picture(tmp_path: Path) -> None:
    picture, output = tmp_path / "a.png", tmp_path / "clip"
    picture.write_bytes(b"picture")
    FakeMotionGenerator().animate(picture, "zoom", output)
    assert (output / "0000.jpg").read_bytes() == b"picture"


def test_b94_groundwork_the_fake_motion_generator_can_make_nothing(tmp_path: Path) -> None:
    motion = FakeMotionGenerator()
    motion.make_nothing_next()
    picture, first, second = tmp_path / "a.png", tmp_path / "one", tmp_path / "two"
    picture.write_bytes(b"picture")
    assert motion.animate(picture, "zoom", first) is False
    assert not first.exists()
    assert motion.animate(picture, "zoom", second) is True
    assert second.is_dir()


def test_the_fake_renderer_writes_one_frame_per_scene_and_records_the_call(
    tmp_path: Path,
) -> None:
    """The timeline and both paths are recorded."""
    timeline = timeline_of(*(entry_of(number, number - 1, 1, tmp_path) for number in (1, 2)))
    frames, audio = tmp_path / "frames", tmp_path / "audio.wav"
    renderer = FakeRenderer()
    renderer.render(timeline, frames, audio)
    assert len(list(frames.iterdir())) == 2
    assert renderer.calls == [Call("render", (timeline, frames, audio))]


def test_the_fake_finisher_records_everything_it_was_asked(tmp_path: Path) -> None:
    finisher = FakeVideoFinisher()
    frames, audio, output = tmp_path / "frames", tmp_path / "a.wav", tmp_path / "v.mp4"
    targets = targets_of()
    finisher.finish(frames, audio, output, 30, targets)
    assert finisher.calls == [Call("finish", (frames, audio, output, 30, targets))]


def test_the_fake_vision_model_says_no_only_to_the_named_question(tmp_path: Path) -> None:
    vision = FakeVisionModel()
    picture = tmp_path / "a.png"
    other = tmp_path / "b.png"
    vision.say_no_to(picture, "two?")
    questions = ["one?", "two?", "three?"]
    assert vision.answer_yes_no(picture, questions, "p", "d", QuestionKind.CHECK) == (
        True,
        False,
        True,
    )
    assert vision.answer_yes_no(other, questions, "p", "d", QuestionKind.CHECK) == (True,) * 3


def test_the_fake_vision_model_refuses_two_scripts_for_one_picture(tmp_path: Path) -> None:
    """The error comes at the scripting line that is wrong, whichever way is scripted second."""
    picture = tmp_path / "a.png"

    scripted_answers = FakeVisionModel()
    scripted_answers.answer_for(picture, (True,))
    with pytest.raises(ValueError, match="use one way"):
        scripted_answers.say_no_to(picture, "one?")

    scripted_no_answer = FakeVisionModel()
    scripted_no_answer.no_answer_for(picture)
    with pytest.raises(ValueError, match="use one way"):
        scripted_no_answer.say_no_to(picture, "one?")

    scripted_no = FakeVisionModel()
    scripted_no.say_no_to(picture, "one?")
    with pytest.raises(ValueError, match="use one way"):
        scripted_no.answer_for(picture, (True,))
    with pytest.raises(ValueError, match="use one way"):
        scripted_no.no_answer_for(picture)


def test_the_fake_image_generator_can_make_nothing_for_one_file_only(tmp_path: Path) -> None:
    painter = FakeImageGenerator()
    skipped, kept = tmp_path / "skipped.png", tmp_path / "kept.png"
    painter.make_nothing_for(skipped)
    assert painter.generate("boat", "flat", skipped) is False
    assert painter.generate("boat", "flat", kept) is True
    assert painter.generate("boat", "flat", skipped) is False


def test_b24_groundwork_fakes_sharing_a_list_show_the_order_of_calls(tmp_path: Path) -> None:
    shared: list[Call] = []
    painter = FakeImageGenerator(shared_calls=shared)
    checker = FakeVisionModel(shared_calls=shared)
    picture = tmp_path / "a.png"
    painter.generate("boat", "flat", picture)
    checker.answer_yes_no(picture, ("one?",), "check", "boat", QuestionKind.CHECK)
    assert [call.method for call in shared] == ["generate", "answer_yes_no"]
    assert len(painter.calls) == len(checker.calls) == 1
