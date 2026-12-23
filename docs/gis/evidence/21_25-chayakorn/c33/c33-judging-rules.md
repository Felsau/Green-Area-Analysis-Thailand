# Judging satellite pictures: can a tree be planted at this point?

Each sheet (jpg) shows up to 6 points in 2 columns, read left to right, top to bottom. Every point has
its id and two views of the same place: left is 80 m across, right is 400 m across for context.
The yellow circle is a 10 m radius around the point; the point itself is the exact centre of the circle.
Use the right view only to understand what the surface is.

Give two separate answers per point, both from the LEFT view.

1) answer: the whole circle
- yes     The circle contains open soil or grass with room for at least one tree (roughly 3 m x 3 m or
          more), and that patch is not a building, road, paved yard, runway, rail or water. Natural
          ground with shrubs or trees on it also counts as yes. A circle that is partly road or roof is
          still yes if such a patch is clearly inside it.
- no      Everything in the circle is roof, road, paved or concrete yard, runway or apron, rail,
          construction structure or water, or the open patch is too small for a tree.
- unsure  Rice field or crop plot that is in use (also when freshly ploughed), or you cannot tell what
          the surface is (for example bare soil or concrete, shallow water or wet soil).

2) centre: the surface exactly at the centre of the circle, one word
- ground   natural ground: soil, grass, shrubs or trees
- road     road, street, paved or concrete yard, car park, runway or apron, rail
- roof     building, roof or other structure
- water    pond, canal, river, sea
- crop     rice field or crop plot in use
- unclear  cannot tell

Do not guess the land-use category. Do not use anything except the picture.
Output one CSV line per point, nothing else: id,answer,centre,reason   (reason: at most 8 English words, no commas)
