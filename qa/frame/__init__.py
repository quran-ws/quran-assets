"""Page frames: a border is drawn once, as a few pieces, and built from them at any size.

`pieces`  reads and writes a drawing (`assets/page-frames/<style>/slices/*.svg`)
`border`  puts the pieces around a page: whole repeats, one even scale, no stretching
`build`   writes every other file of a frame from its drawing (`qa build --type page-frames`)
"""
