"""Blind visual annotations inside selected Ruttan windows, page pixels."""

# Each window is defined on the original full resolution raster.
# Source crop origin, box in half-scale preview, relative points and indexed typed links.
WINDOWS = {
    "RuttanVerified/50": [
        (500, 350, (458, 25, 810, 190), [(486, 54), (779, 54)], [(0, 1, "solid")]),
        (
            2000,
            750,
            (10, 10, 304, 538),
            [(28, 94), (221, 42), (259, 94), (188, 235), (72, 438), (83, 508)],
            [(0, 2, "solid")],
        ),
        (
            2000,
            750,
            (755, 260, 814, 490),
            [(800, 282), (800, 431), (800, 464)],
            [(0, 1, "solid"), (1, 2, "solid")],
        ),
    ],
    "RuttanVerified/51": [
        (800, 300, (40, 25, 205, 204), [(81, 59), (128, 83)], []),
        (
            800,
            300,
            (60, 247, 330, 368),
            [(105, 284), (262, 284), (146, 317), (293, 317)],
            [(0, 1, "non-solid"), (2, 3, "non-solid")],
        ),
        (
            2100,
            930,
            (55, 55, 258, 370),
            [(84, 159), (150, 225), (187, 81), (187, 357), (249, 209), (249, 291)],
            [(2, 3, "solid"), (4, 5, "solid")],
        ),
    ],
}
