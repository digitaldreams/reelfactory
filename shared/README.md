# shared: global assets

**Rule: an asset that more than one video or page can use lives here, once. It is not copied into videos.**

Put here: fonts, sound effects, transitions, reusable pictures and clips.

Do not put here:

- assets of one page only (logo, end card, colours): `profiles/<page>/theme/`
- files made or supplied for one video: `videos/<id>/`

Lookup order by name: the video, then the page theme, then `shared/`.

The engine only reads this folder. Changing or deleting a file here can change how an old video rebuilds.
