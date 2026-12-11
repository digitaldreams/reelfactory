"""Split the profile's `prompts/video-check.md` into the judging prompt and the questions.

The file holds the judging prompt, plus three optional lists under the fixed headings
`## Scene questions`, `## Hook questions` and `## Whole video questions` (README decision 94).
"""

from reelfactory.application.question_file import read_question_file
from reelfactory.domain.profile import VIDEO_CHECK_FILE, VideoCheckPrompt

SCENE_HEADING = "## Scene questions"
HOOK_HEADING = "## Hook questions"
WHOLE_VIDEO_HEADING = "## Whole video questions"


def read_video_check_file(text: str) -> tuple[VideoCheckPrompt, list[str]]:
    """Return the parsed file and a plain line for each problem found (empty when it is fine)."""
    headings = (SCENE_HEADING, HOOK_HEADING, WHOLE_VIDEO_HEADING)
    parsed, problems = read_question_file(text, VIDEO_CHECK_FILE, headings)
    video_check = VideoCheckPrompt(
        judging_prompt=parsed.judging_prompt,
        scene_questions=parsed.questions[SCENE_HEADING],
        hook_questions=parsed.questions[HOOK_HEADING],
        whole_video_questions=parsed.questions[WHOLE_VIDEO_HEADING],
    )
    return video_check, problems
