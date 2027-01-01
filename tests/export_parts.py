"""The export settings and the post.toml text the export tests of the CLI share."""

EXPORT_PART = """
[export]
ai_label = true
made_for_kids = false
youtube_channel_id = "UC1"
youtube_category = 27
facebook_page_id = "PG1"
"""
POST = """reminders = ["Turn on the AI label."]
first_comment = "A comment"

[facebook]
text = "Text for Facebook."

[youtube]
title = "A title"
description = "A description"
tags = ["one", "two"]
"""
