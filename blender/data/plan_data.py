"""Hand-measured plan of 35 Coppice Avenue, Great Shelford.

All plan coordinates are pixels of cloudpano-knABoFXXo/floorplan/floorplan_original.jpg (1600x720,
Bidwells floorplan, ~0.0377 m/px).  Each floor's drawing is mapped into the ground-floor drawing's pixel
frame by OFF[floor] and then to metres by px_to_world().

Walls:    (x0, y0, x1, y1, kind)   kind in {'ext', 'int'}; rectangle of the wall in the floor's own pixels.
Openings: dict(id, at=(axis, line, a, b), kind, ...)  axis 'h' = opening in a wall running along x
          (line = wall centre y, a..b = x span); axis 'v' = wall running along y (line = wall centre x).
          kind: window | door | double | french | bifold | slider | arch | cupboard | glazing
          sill/head heights are metres above that floor's finished floor level.
Where the 360 tour showed the drawing to be wrong/incomplete, entries are tagged src='pano'.
"""

S = 0.0377            # metres per drawing pixel
X0, Y0 = 49.0, 432.0  # world origin = outer front-left corner region of ground drawing

OFF = {
    'ground': (0, 0),
    'first': (-697, 0),
    'second': (-1313.5, -5.5),   # stair to 2nd floor aligns: 2nd-floor x 1450..1532 <-> 1st-floor 841..909
    'garage': (-352, -462),      # garage stands ~2.2 m in front of the play-room end of the front elevation
    'studio': (-302 - 352, -462 + 7),  # studio drawing: right walls align with garage drawing
}

def px_to_world(floor, px, py):
    ox, oy = OFF[floor]
    return ((px + ox - X0) * S, (Y0 - (py + oy)) * S)

# ---------------------------------------------------------------- levels (metres)
LEVELS = {
    'ground': dict(z=0.00, ceiling=2.65),
    'first':  dict(z=2.95, ceiling=2.50),
    'second': dict(z=5.75, ceiling=2.35),
}

# ================================================================= GROUND FLOOR
GROUND_WALLS = [
    # front block (play room, boot room, lobby, sitting room) -----------------
    (49, 52, 259, 58, 'ext'),     # side wall (play/boot room)
    (49, 52, 55, 431, 'ext'),     # front elevation
    (253, 52, 259, 199, 'ext'),   # boot room rear wall (exterior above stair-window line)
    (176, 58, 180, 195, 'int'),   # play room | boot room
    (55, 191, 180, 195, 'int'),   # play room / lobby+hall
    (176, 195, 259, 199, 'int'),  # boot room / hall
    (130, 191, 134, 282, 'int'),  # lobby | hall
    (55, 256, 130, 260, 'int'),   # lobby / cloaks cupboard
    (55, 278, 134, 282, 'int'),   # cloaks / sitting room
    (134, 256, 170, 260, 'int'),  # sitting room entrance (double doors)
    (170, 248, 174, 282, 'int'),  # WC left
    (174, 248, 248, 252, 'int'),  # WC top
    (239, 248, 248, 282, 'int'),  # WC right / duct
    (170, 278, 253, 282, 'int'),  # WC / sitting room
    (253, 277, 259, 431, 'ext'),  # sitting room side wall
    (49, 425, 259, 431, 'ext'),   # sitting room end wall (chimney)
    (136, 418, 175, 425, 'int'),  # chimney breast
    # hall / stair ----------------------------------------------------------------
    (259, 277, 313, 283, 'ext'),  # hall south wall with window
    (259, 121, 322, 127, 'ext'),  # stair window wall (north)
    (320, 90, 326, 127, 'ext'),   # utility outer wall
    (322, 127, 325, 198, 'int'),  # stair | utility
    (322, 194, 371, 198, 'int'),  # utility bottom
    (367, 90, 371, 251, 'int'),   # utility+hall | kitchen
    # kitchen / family / garden room ---------------------------------------------
    (320, 90, 506, 96, 'ext'),    # utility + kitchen rear wall
    (500, 90, 506, 159, 'ext'),   # kitchen return
    (500, 153, 586, 159, 'ext'),  # breakfast area wall
    (311, 247, 317, 372, 'ext'),  # family room left (outside)
    (313, 247, 496, 252, 'int'),  # hall+kitchen / family room
    (493, 247, 496, 314, 'int'),  # family room | dining
    (493, 308, 499, 372, 'ext'),  # family room right (outside)
    (311, 366, 499, 372, 'ext'),  # family room garden wall
    (496, 308, 586, 314, 'ext'),  # dining south wall
    # garden room posts (glazed walls are made by openings/glazing elements)
    (580, 142, 590, 159, 'ext'), (684, 142, 695, 157, 'ext'),
    (580, 308, 590, 319, 'ext'), (684, 307, 695, 319, 'ext'),
    (582, 206, 586, 212, 'ext'), (582, 254, 586, 260, 'ext'),   # piers kitchen|garden room
    (689, 229, 695, 236, 'ext'),  # bifold centre post
    (584, 159, 586, 308, 'virt'), # kitchen/dining | garden room (open; closes the room polygon only)
]

GROUND_OPENINGS = [
    # front block
    dict(id='g_play_front', at=('v', 52, 93, 142), kind='window', sill=0.55, head=2.25, panes=(3, 4)),
    dict(id='g_boot_rear', at=('v', 256, 72, 100), kind='window', sill=0.90, head=2.25),
    dict(id='g_play_door', at=('h', 193, 151, 172), kind='door', head=2.10),
    dict(id='g_front_door', at=('v', 52, 210, 238), kind='frontdoor', head=2.25),
    dict(id='g_lobby_hall', at=('v', 132, 207, 246), kind='double', head=2.20),
    dict(id='g_cloaks', at=('h', 258, 73, 112), kind='cupboard', head=2.20),
    dict(id='g_sit_entr', at=('h', 258, 135, 170), kind='double', head=2.20),
    dict(id='g_wc_door', at=('h', 250, 194, 215), kind='door', head=2.10),
    dict(id='g_sit_win1', at=('h', 428, 85, 114), kind='window', sill=0.55, head=2.25),
    dict(id='g_sit_win2', at=('h', 428, 197, 227), kind='window', sill=0.55, head=2.25),
    dict(id='g_sit_front1', at=('v', 52, 300, 330), kind='window', sill=0.55, head=2.25, src='pano'),
    dict(id='g_sit_front2', at=('v', 52, 372, 402), kind='window', sill=0.55, head=2.25, src='pano'),
    dict(id='g_sit_fr1', at=('v', 256, 300, 332), kind='french', head=2.25, src='pano'),
    dict(id='g_sit_fr2', at=('v', 256, 368, 400), kind='french', head=2.25, src='pano'),
    # hall / stair / utility
    dict(id='g_hall_south', at=('h', 280, 262, 308), kind='screen', sill=0.0, head=2.96, transoms=(2.25,), src='pano'),
    dict(id='g_stair_north', at=('h', 124, 263, 319), kind='screen', sill=1.20, head=2.96, src='pano10'),
    dict(id='g_util_win', at=('h', 93, 334, 343), kind='window', sill=1.05, head=2.25),
    dict(id='g_util_door', at=('h', 93, 344, 365), kind='extdoor', head=2.10),
    dict(id='g_util_kit', at=('v', 369, 113, 133), kind='door', head=2.10),
    dict(id='g_hall_kit', at=('v', 369, 205, 242), kind='double', head=2.20, glazed=True),
    # kitchen
    dict(id='g_kit_sink', at=('h', 93, 418, 447), kind='window', sill=1.05, head=2.25),
    dict(id='g_kit_brk', at=('h', 156, 525, 559), kind='window', sill=0.90, head=2.25),
    dict(id='g_din_south', at=('h', 311, 523, 558), kind='window', sill=0.90, head=2.25),
    # family room
    dict(id='g_fam_door', at=('h', 250, 455, 479), kind='door', head=2.10),
    dict(id='g_fam_left', at=('v', 314, 290, 326), kind='window', sill=0.55, head=2.25),
    dict(id='g_fam_right', at=('v', 496, 331, 347), kind='window', sill=0.55, head=2.25),
    dict(id='g_fam_side1', at=('h', 369, 370, 386), kind='window', sill=0.55, head=2.25),
    dict(id='g_fam_french', at=('h', 369, 386, 425), kind='french', head=2.25),
    dict(id='g_fam_side2', at=('h', 369, 425, 441), kind='window', sill=0.55, head=2.25),
]

# garden room: lightweight aluminium glazed box (made by its own builder)
GARDEN_ROOM = dict(x0=586, y0=142, x1=695, y1=319, height=2.70, floor=-0.32,   # two steps down (pano 08)
                   roof='flat_lantern',
                   north_glazing=(590, 684), south_glazing=(590, 684),
                   bifolds=[(157, 229), (236, 307)], open_to_kitchen=(159, 308))

# ================================================================= FIRST FLOOR (own drawing pixels)
FIRST_WALLS = [
    # front block
    (746, 52, 752, 431, 'ext'),   # front elevation
    (746, 52, 956, 58, 'ext'),    # side wall
    (949, 52, 956, 127, 'ext'),   # rear wall of bath (outside above stair window)
    (950, 127, 954, 194, 'int'),  # bath | stair void
    (876, 52, 880, 163, 'int'),   # bedroom 4 | bathroom
    (880, 108, 911, 115, 'int'),  # bath: shower enclosure wall
    (880, 159, 950, 163, 'int'),  # bathroom bottom
    (909, 160, 913, 253, 'int'),  # bed4 / landing, airing cupboard
    (752, 194, 913, 198, 'int'),  # bed4 / ensuite+cupboard
    (815, 198, 840, 204, 'int'),  # ensuite duct
    (837, 198, 841, 282, 'int'),  # ensuite+dressing | stair2
    (752, 238, 840, 242, 'int'),  # ensuite / dressing
    (841, 248, 913, 252, 'int'),  # airing cupboard / stair to 2nd
    (752, 278, 913, 282, 'int'),  # dressing+stair2 / bedroom 2
    (909, 278, 913, 317, 'int'),  # bedroom 2 | landing
    (850, 313, 854, 431, 'int'),  # bedroom 2 | bedroom 5
    (854, 313, 950, 317, 'int'),  # bedroom 5 / landing
    (950, 278, 956, 431, 'ext'),  # bedroom 5 rear
    (746, 425, 956, 431, 'ext'),  # end wall
    (956, 278, 1013, 284, 'ext'), # landing south wall with window
    (956, 121, 1022, 127, 'ext'), # stair window wall (north)
    # rear wing
    (1016, 91, 1022, 128, 'ext'), (1018, 128, 1022, 218, 'int'), (1022, 91, 1028, 121, 'int'),
    (1022, 181, 1026, 218, 'int'),
    (1016, 91, 1202, 97, 'ext'),  # bathroom + dressing rear wall
    (1196, 91, 1202, 160, 'ext'),
    (1111, 97, 1115, 218, 'int'), # bathroom | dressing
    (1115, 187, 1163, 191, 'int'),# dressing / corridor
    (1163, 156, 1167, 218, 'int'),(1163, 251, 1167, 313, 'int'),
    (1167, 156, 1284, 160, 'ext'),# principal bedroom north
    (1278, 154, 1284, 315, 'ext'),# principal bedroom east (balcony)
    (1167, 309, 1284, 315, 'ext'),# principal bedroom south
    (1165, 190, 1169, 254, 'virt'),# principal bedroom | lobby (open; closes the room polygon only)
    (1196, 309, 1202, 373, 'ext'),# bedroom 3 east
    (1007, 278, 1013, 373, 'ext'),# ensuite 3 west
    (1009, 248, 1013, 278, 'int'),
    (1007, 367, 1202, 373, 'ext'),# bedroom 3 south
    (1018, 214, 1111, 218, 'int'),# bathroom bottom
    (1069, 218, 1073, 255, 'int'),# landing | corridor
    (1013, 248, 1069, 252, 'int'),# landing / bed3 lobby
    (1073, 251, 1167, 255, 'int'),# corridor / bedroom 3
    (1038, 252, 1042, 298, 'int'),# lobby | bedroom 3
    (1013, 294, 1064, 298, 'int'),# lobby / ensuite 3
    (1060, 294, 1064, 373, 'int'),# ensuite 3 | bedroom 3
]

FIRST_OPENINGS = [
    dict(id='f_bed4_front', at=('v', 749, 93, 142), kind='window', sill=0.55, head=2.28, src='photo'),
    dict(id='f_bath_east', at=('v', 953, 66, 96), kind='window', sill=0.75, head=2.28, src='pano 38: window over the bath end'),
    dict(id='f_bed4_north', at=('h', 55, 779, 808), kind='window', sill=0.75, head=2.28, src='listing image-15 / pano 39'),
    dict(id='f_ens_front', at=('v', 749, 207, 222), kind='window', sill=1.05, head=2.15, src='photo'),
    dict(id='f_bed2_w1', at=('v', 749, 317, 347), kind='window', sill=0.55, head=2.28),
    dict(id='f_bed2_w2', at=('v', 749, 381, 411), kind='window', sill=0.55, head=2.28),
    dict(id='f_end_w1', at=('h', 428, 770, 800), kind='window', sill=0.55, head=2.28),
    dict(id='f_end_w2', at=('h', 428, 888, 918), kind='window', sill=0.55, head=2.28),
    dict(id='f_bed5_rear', at=('v', 953, 371, 401), kind='window', sill=0.55, head=2.28),
    dict(id='f_stair_n', at=('h', 124, 958, 1014), kind='screen', sill=0.0, head=2.45, transoms=(0.12,), src='pano10'),
    dict(id='f_land_s', at=('h', 281, 960, 1006), kind='screen', sill=0.0, head=2.15, transoms=(0.9,), src='pano'),
    dict(id='f_bath_n', at=('h', 94, 1036, 1066), kind='window', sill=1.00, head=2.15),
    dict(id='f_pb_w1', at=('v', 1281, 200, 217), kind='screen', sill=0.0, head=2.28, src='pano25'),
    dict(id='f_pb_balc', at=('v', 1281, 218, 258), kind='french', head=2.28),
    dict(id='f_pb_w2', at=('v', 1281, 259, 278), kind='screen', sill=0.0, head=2.28, src='pano25'),
    dict(id='f_pb_juliet', at=('h', 312, 1219, 1257), kind='french', head=2.28, juliet=True),
    dict(id='f_bed3_e', at=('v', 1199, 335, 351), kind='window', sill=0.55, head=2.28),
    dict(id='f_bed3_juliet', at=('h', 370, 1081, 1119), kind='french', head=2.28, juliet=True),
    # internal doors
    dict(id='f_bed4_door', at=('v', 911, 170, 190), kind='door', head=2.05),
    dict(id='f_bath_door', at=('h', 161, 923, 944), kind='door', head=2.05),
    dict(id='f_airing', at=('v', 911, 213, 234), kind='door', head=2.05),
    dict(id='f_ens_door', at=('h', 240, 778, 799), kind='door', head=2.05),
    dict(id='f_dress_door', at=('h', 280, 772, 818), kind='double', head=2.05),
    dict(id='f_bed2_door', at=('v', 911, 288, 308), kind='door', head=2.05),
    dict(id='f_bed5_door', at=('h', 315, 920, 941), kind='door', head=2.05),
    dict(id='f_fbath_door', at=('v', 1113, 192, 213), kind='door', head=2.05),
    dict(id='f_dress2_door', at=('h', 189, 1134, 1155), kind='arch', head=2.05, src='pano30'),
    dict(id='f_corr_door', at=('v', 1071, 222, 243), kind='door', head=2.05),
    dict(id='f_lobby_door', at=('h', 250, 1015, 1036), kind='door', head=2.05),
    dict(id='f_bed3_door', at=('v', 1040, 256, 276), kind='door', head=2.05),
    dict(id='f_ens3_door', at=('v', 1062, 324, 346), kind='door', head=2.05),
]

BALCONY = dict(x0=1284, y0=196, x1=1330, y1=281)   # first-floor drawing px, over garden room

# ================================================================= SECOND FLOOR (own drawing pixels)
SECOND_WALLS = [
    # knee/partition walls inside the roof; outer line = 1.0 m knee wall under the slopes
    (1398, 92, 1538, 97, 'ext'), (1398, 92, 1403, 402, 'ext'), (1532, 92, 1538, 402, 'ext'),
    (1398, 396, 1538, 402, 'ext'),
    (1403, 197, 1532, 201, 'int'),   # bedroom 7 / landing+shower
    (1444, 201, 1448, 261, 'int'),   # landing | shower room
    (1448, 257, 1532, 261, 'int'),   # shower / stair
    (1403, 284, 1532, 288, 'int'),   # stair+landing / bedroom 6
]
SECOND_OPENINGS = [
    dict(id='s_bed7_door', at=('h', 199, 1420, 1441), kind='door', head=2.00),
    dict(id='s_show_door', at=('v', 1446, 212, 235), kind='door', head=2.00),
    dict(id='s_bed6_door', at=('h', 286, 1421, 1442), kind='door', head=2.00),
]
# dormers: (side, y0, y1) in 2nd-floor px; side 'front' = x small (front elevation), 'rear'
DORMERS = [('front', 146, 187), ('rear', 146, 187), ('front', 302, 341), ('rear', 302, 341)]
ROOFLIGHTS_SECOND = [('front', 1406, 212, 1430, 236), ('rear', 1501, 222, 1530, 240)]

# ================================================================= GARAGE + STUDIO
GARAGE_WALLS = [
    (49, 502, 343, 508, 'ext'), (49, 502, 55, 672, 'ext'), (337, 502, 343, 672, 'ext'),
    (49, 665, 343, 672, 'ext'),
    (286, 508, 290, 610, 'int'), (288, 608, 292, 665, 'int'),   # garage | hall + WC
    (292, 609, 338, 613, 'int'),                                 # hall / WC
]
GARAGE_OPENINGS = [
    dict(id='k_door2', at=('h', 668, 140, 200), kind='garage', head=2.10),
    dict(id='k_door3', at=('h', 668, 215, 276), kind='garage', head=2.10),
    dict(id='k_hall_win', at=('h', 668, 295, 311), kind='window', sill=0.85, head=2.10, src='photo'),
    dict(id='k_wc_win', at=('h', 668, 326, 334), kind='window', sill=1.05, head=2.10, src='photo'),
    dict(id='k_ext_door', at=('v', 340, 580, 601), kind='extdoor', head=2.10),
    dict(id='k_int_door', at=('v', 288, 583, 603), kind='door', head=2.05),
    dict(id='k_wc_door', at=('h', 611, 300, 315), kind='door', head=2.05),
]
GARAGE = dict(eaves=3.05, pitch=50.0, ridge_end_left='gable', ridge_end_right='hip',
              studio_floor=2.55, oculus=dict(diam=1.05, z=4.55))
STUDIO_WALLS = [
    (397, 512, 403, 654, 'int'),    # end partition (storage beyond, under gable)
    (588, 518, 592, 600, 'int'), (588, 597, 640, 602, 'int'),   # stair enclosure
]
STUDIO_DORMERS = [(422, 457), (480, 515), (537, 572)]   # studio drawing px x-ranges

# ================================================================= ROOMS (label point in the floor's own px, floor finish,
# wall paint) – finishes and colours taken from the 360 tour
ROOMS = {
    'ground': [
        ('Play Room', (110, 120), 'oak', 'blue'), ('Boot Room', (215, 120), 'oak', None),
        ('Lobby', (92, 225), 'oak', None), ('Cloaks', (92, 268), 'oak', None), ('Hall', (200, 222), 'oak_x', None),
        ('WC', (205, 265), 'oak', 'charcoal'), ('Sitting Room', (150, 350), 'oak', None),
        ('Stair Hall', (290, 230), 'oak', None), ('Utility', (345, 150), 'ptile', None),
        ('Kitchen', (430, 170), 'oak', None), ('Family Room', (400, 310), 'oak', None),
        ('Dining', (540, 230), 'oak', None),
    ],
    'first': [
        ('Bedroom 4', (810, 120), 'carpet', None), ('Bathroom', (915, 135), 'ptile', None),
        ('Ensuite 2', (790, 218), 'ptile', None), ('Dressing 2', (790, 260), 'carpet', None),
        ('Bedroom 2', (800, 360), 'carpet', None), ('Bedroom 5', (900, 370), 'carpet', 'green'),
        ('Landing', (980, 200), 'carpet', None), ('Family Bathroom', (1065, 150), 'ptile', None),
        ('Dressing Room', (1140, 140), 'carpet', 'pink'), ('Corridor', (1110, 235), 'carpet', 'pink'),
        ('Principal Bedroom', (1225, 235), 'carpet', 'pink'), ('Bedroom 3', (1120, 320), 'carpet', 'green'),
        ('Ensuite 3', (1030, 335), 'ptile', None), ('Bed 3 Lobby', (1025, 275), 'carpet', None),
    ],
    'second': [
        ('Bedroom 7', (1470, 140), 'carpet', None), ('Landing 2', (1420, 240), 'carpet', None),
        ('Shower Room', (1490, 230), 'ptile', None), ('Bedroom 6', (1470, 340), 'carpet', None),
    ],
}
PAINTS = {'blue': (0.13, 0.25, 0.46), 'charcoal': (0.16, 0.17, 0.19), 'green': (0.70, 0.78, 0.70),
          'pink': (0.86, 0.64, 0.54)}

# ================================================================= STAIRS (world metres; see build/lib/interior.py)
# main dog-leg stair in the stair hall behind the front block: flight A rises north, half landing under the
# north stair window, flight B rises south to the first-floor landing.
MAIN_STAIR = dict(x_a=(7.93, 8.88), x_b=(9.26, 10.26), landing=(10.25, 11.52), risers=16,
                  n_a=7, going=0.257, going_b=0.25, z0=0.0, z1=2.95)
# double-height void in front of the glazed hall screen (first floor), world metres
HALL_VOID = (7.94, 5.86, 9.60, 7.45)
# light shaft + rooflights above the stair (first-floor ceiling opening)
STAIR_LIGHTWELL = (8.05, 9.20, 10.15, 11.35)
LOFT_STAIR = dict(x=(3.58, 6.15), y=(5.83, 6.77), risers=14, z0=2.95, z1=5.75)   # rises towards -x

# ================================================================= FIXTURES (floor px rect, wall side, options)
# positions from the floorplan symbols; styles from the 360 tour
FIXTURES = {
    'ground': [
        ('basin', (175, 258, 185, 272), 'w', dict(vanity=False)),
        ('wc', (224, 256, 239, 272), 'e', {}),
        ('base_run', (371, 96, 500, 112), 'n', dict(sink_at=2.32, wall_units=[(0.0, 1.35), (3.3, 4.85)])),
        ('tall_units', (371, 140, 388, 192), 'w', dict(ovens=2)),
        ('island', (415, 135, 447, 203), None, dict(hob=True)),
        ('base_run', (326, 110, 340, 178), 'w', dict(sink_at=1.64, top='quartz', wall_units=[(0.0, 2.5)])),
        ('wardrobe', (182, 58, 250, 74), 'n', dict(h=2.35)),
    ],
    'first': [
        ('wc', (881, 66, 899, 82), 'w', {}), ('basin', (881, 85, 897, 102), 'w', dict(grey=True)),
        ('bath', (930, 57, 950, 104), 'e', {}), ('shower', (881, 115, 910, 158), 'w', {}),
        ('towel_rail', (930, 140, 945, 158), 'e', {}),
        ('wc', (761, 203, 773, 220), 'n', {}), ('basin', (784, 203, 800, 216), 'n', {}),
        ('shower', (815, 199, 837, 237), 'e', {}),
        ('shower', (1014, 298, 1060, 320), 'n', {}), ('wc', (1016, 344, 1030, 367), 's', {}),
        ('basin', (1040, 350, 1054, 367), 's', {}),
        ('wc', (1028, 97, 1044, 113), 'n', {}), ('basin', (1022, 121, 1037, 180), 'w', dict(double=True, grey=True)),
        ('bath', (1089, 126, 1111, 178), 'e', {}), ('shower', (1027, 187, 1068, 214), 's', {}),
        ('towel_rail', (1090, 182, 1105, 214), 'e', {}),
        ('wardrobe', (1115, 97, 1130, 187), 'w', {}), ('wardrobe', (1182, 97, 1196, 156), 'e', {}),
        ('wardrobe', (1130, 97, 1182, 112), 'n', {}),
        ('wardrobe', (752, 242, 767, 278), 'w', {}), ('wardrobe', (822, 242, 837, 278), 'e', {}),
        ('wardrobe', (752, 58, 768, 74), 'n', {}), ('wardrobe', (818, 58, 876, 74), 'n', {}),   # bedroom 4 fitted (image-15)
    ],
    'second': [
        ('basin', (1466, 201, 1482, 217), 'n', {}), ('wc', (1500, 201, 1513, 222), 'n', {}),
        ('shower', (1448, 234, 1480, 257), 's', {}),
    ],
}
