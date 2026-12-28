"""The export settings and the post text the export tests of the CLI share."""

EXPORT_PART = """
[export]
ai_label = true
made_for_kids = false
youtube_channel_id = "UC1"
youtube_category = 27
facebook_page_id = "PG1"
"""
POST = """Before posting:
- Turn on the AI label.

## Facebook Reel

Text for Facebook.

## YouTube Short

**Title**

A title

**Description**

A description

**Tags**

one, two

## First comment (pin it, both places)

A comment
"""
