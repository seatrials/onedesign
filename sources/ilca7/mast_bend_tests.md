# ILCA 7 mast stiffness and bend (found 2026-12-21)

**Magnander (2022)**, MSc thesis, Chalmers, CC BY 4.0, https://zenodo.org/records/7864730 (magnander_2022_msc.pdf)
- Table 5.6: aluminium, E 60 GPa. Bottom section radii 31.75 / 28.75 mm, EI 15,692 N m2; top section 25.60 / 23.60 mm, EI 5,622 N m2.
- Table 5.8, a full-size mast clamped at the deck and loaded, mean of five tests: deflection 0, 0.0160, 0.0455, 0.1201,
  0.2243 m at 0, 1.25, 2.5, 4.153, 5.805 m above the deck. As fractions of the tip: 0.071, 0.203, 0.535, 1. The model's
  curve (height squared) gives 0.046, 0.185, 0.512, 1: within 3 % of the tip's deflection.
- Table 5.7: four masts weighed (the bottom and top labels look exchanged in the thesis: 2.74-2.89 and 4.67-4.69 kg).
- Table 3.1: MKI and MKII edge lengths, and 7.06 m2 quoted for both sails.

**ANZIAM Journal paper on the Laser mast** (https://journal.austms.org.au/ojs/index.php/ANZIAMJ/article/view/2291/1351, not redistributed)
Rig set up indoors and trimmed for heavy wind, no wind load: 261 mm at the tip measured, 328 mm by finite elements.

**Under sail**: about 0.75 m (0.67 to 0.90 with the assumed curve) with the boom drooping 7.9 deg, measured on
commons_adler_2019_02.jpg (../measurements/ilca7_mast_bend_from_adler_photo.py).
A second photo, commons_laser_1_e5900.jpg (light air, seen from the quarter), gives 0.82 to 0.95 m with the boom about 5.4 deg
down (../measurements/ilca7_bend_from_laser_1_photo.py). It is the weaker of the two: the boom's ends miss by 17 px, the photo
was cropped, and sideways bend cannot be told from bend aft.
The model reaches its 0.8 m limit with the boom 4.2 deg down. That is too much bend by the first photo and about right by the
second, so the model has not been changed.
