"""Hand-written per-prompt plans. Tuples hold object, color, center,
100-unit viewport width in screen pixels, and optional rotation in degrees."""
from .shapes import r
B='#1d66db'
G='#20913b'
Y='#ffd52c'
P='#eb69ad'
R='#dc252a'
O='#f77b12'
K='#202326'
W='#fffdf8'
N='#885732'
V='#883eb6'
S='#a6bcc9'
T='#42a5ac'
D='#45596d'
A='#cb8b50'

def plans():
    out={}
    def add(n,*obj,axis='',first=0,size=False,floor=0):
        bg=r(0,floor,576,432-floor,0,'#ded3c0').replace('/>',' stroke="none"/>') if floor else ''
        out[f'ge-{n:03d}']=([(*x,0) if len(x)==5 else x for x in obj],bg,axis,first,size)
    add(5,('umbrella',B,173,156,317,-7),('cat',Y,289,289,216),('glass',O,463,294,168),floor=295)
    add(6,('boat',B,287,107,283),('broccoli',G,137,299,176),('glove',R,410,292,199,13),floor=215)
    add(9,('chair',V,147,215,290),('bottle',B,346,281,162),('vase',W,468,242,248),floor=276)
    add(12,('glass',N,92,251,210),('microwave',B,287,168,291),('cup',P,467,312,160),floor=200)
    add(14,('suitcase',R,139,235,297),('light',P,407,174,305),('orange',Y,302,336,123),floor=297)
    add(15,('glove',N,121,299,209,-6),('elephant',K,348,151,310),('bowl',W,395,351,164),floor=224)
    add(21,('bench',W,214,247,380),('sign',Y,466,167,296),('tie',P,217,306,147,74),floor=293)
    add(27,('sink',B,196,214,345),('bottle',P,447,151,238),('mouse',K,464,336,128,14))
    add(29,('oven',W,146,225,279),('giraffe',B,381,190,364),('cat',N,481,311,158),floor=293)
    add(35,('tv',N,157,126,270),('bear',K,116,311,179),('ball',V,284,337,133),('chair',Y,436,215,281),floor=290)
    def pair(n,a,b,axis='lr',size=False,floor=0):
        add(n,*a,*b,axis=axis,first=len(a),size=size,floor=floor)
    def row(obj,color,y,z,xs,angle=0):
        return [(obj,color,x,y,z,angle) for x in xs]
    def col(obj,color,x,z,ys,angle=0):
        return [(obj,color,x,y,z,angle) for y in ys]
    tri=[103,288,473]
    two=[156,420]
    pair(42,row('glove',N,105,176,two),row('cow',W,319,166,tri),'tb',floor=260)
    pair(44,[('suitcase',T,162,205,287)],[('bag',N,424,262,205)],floor=286)
    pair(48,row('chair',N,120,175,tri),row('plane',S,323,185,tri),'tb')
    pair(67,row('zebra',W,98,182,tri),row('apple',R,323,161,two),'tb',floor=226)
    pair(68,[('ball',O,83,131,147),('ball',T,206,202,146),('ball',W,93,308,128)],col('orange',O,424,186,[128,307]))
    pair(70,row('bottle',T,250,285,[75,215]),col('cow',W,434,211,[122,305]),floor=225)
    pair(71,[('carrot',O,281,109,223,35)],[('book',B,278,319,206,-5)],'tb')
    pair(77,row('broccoli',G,117,191,two),row('surfboard',B,316,253,two,74),'tb')
    pair(79,row('boat',W,100,232,two),col('ski',R,289,281,[260,357],80),'tb',floor=220)
    pair(80,[('brush',T,289,113,346)],row('bench',N,310,181,tri),'tb')
    pair(86,[('bag',R,285,107,222)],[('sandwich',P,281,319,286)],'tb')
    pair(87,[('disc',R,148,207,252)],[('knife',O,431,212,310,58)])
    pair(89,[('mouse',N,132,206,234,14)],[('ball',V,438,211,262)])
    pair(90,[('chair',G,151,204,289)],[('mouse',N,431,296,137,-12)],floor=252)
    pair(92,[('clock',G,154,148,210)],[('table',N,429,250,291)],floor=296)
    pair(93,[('cat',V,290,115,200)],[('snowboard',B,279,320,471)],'tb')
    pair(113,[('spoon',Y,293,122,381,-8)],[('skate',N,287,311,420)],'tb')
    pair(115,[('toilet',W,289,111,227)],[('cat',O,285,324,197)],'tb',floor=295)
    pair(117,[('cup',Y,288,108,240)],[('hotdog',O,288,315,310)],'tb')
    pair(120,[('horse',P,139,190,304)],[('bear',O,435,283,208)],floor=288)
    add(122,*row('clock',O,122,226,two),('ski',R,281,328,332,80))
    add(126,*row('glass',B,142,226,tri),('disc',K,285,331,193))
    add(129,*row('apple',O,126,165,tri),('bowl',G,289,286,284))
    add(130,('dog',G,174,270,235),('umbrella',W,388,188,340,13),floor=287)
    add(131,*row('moto',G,319,182,tri),('horse',O,289,125,253),floor=209)
    add(136,*row('cake',Y,126,220,two),*row('spoon',O,310,244,two,-23))
    add(140,('tv',V,286,134,301),*row('book',O,314,182,two,5),floor=245)
    add(156,*row('sheep',B,122,256,two),('ski',N,288,326,379,82),floor=225)
    add(157,*col('orange',V,147,189,[120,309]),*col('banana',G,395,224,[117,321]))
    add(158,*row('toaster',N,312,257,two),('kite',R,276,104,207,8),floor=257)
    add(164,('glass',T,120,112,170),*row('remote',K,114,147,[277,425],21),*row('suitcase',N,307,202,tri),floor=258)
    add(166,('suitcase',T,140,303,197),*row('elephant',S,111,179,tri),('cat',A,408,313,174),floor=173)
    add(170,*row('sofa',T,124,177,tri),*row('cake',P,298,195,two),floor=215)
    add(175,('bed',N,287,102,208),*row('sofa',G,244,221,two),('disc',R,277,363,104),floor=201)
    add(179,*row('bench',N,225,208,two),*row('book',R,353,140,two,-4),*row('zebra',W,92,150,tri),floor=116)
    add(184,('backpack',R,285,321,178),*row('sink',S,281,171,[111,466]),*row('cow',W,107,217,two),floor=208)
    add(189,*row('cup',B,103,158,tri),*row('scissors',R,301,196,two,23))
    add(193,*row('sheep',W,91,169,tri),*row('skate',O,210,165,tri),*row('bag',N,342,145,tri),floor=147)
    add(194,*row('oven',S,120,183,tri),*row('dog',N,322,163,tri),floor=180)
    add(200,*col('fork',S,93,169,[122,318],-18),*col('light',K,503,131,[77,211,346]),('horse',N,291,224,264))
    pair(209,[('plant',N,159,197,330)],[('tv',K,424,279,214)],size=True,floor=270)
    pair(210,[('brush',B,289,100,522,-5)],[('ski',R,291,318,212,59)],'tb',True)
    pair(218,[('cow',W,288,104,272)],[('scissors',R,282,321,138,12)],'tb',True,floor=222)
    pair(220,[('clock',T,294,105,220)],[('scissors',B,287,323,115,-34)],'tb',True)
    pair(225,[('microwave',S,153,217,287)],[('train',R,429,262,157)],size=True,floor=251)
    pair(230,[('disc',R,154,206,291)],[('truck',B,425,271,153)],size=True,floor=260)
    pair(232,[('cake',P,152,210,284)],[('sink',W,435,270,174)],size=True,floor=243)
    pair(235,[('snowboard',R,284,106,490)],[('zebra',W,283,318,140)],'tb',True)
    pair(237,[('apple',R,140,197,284)],[('ski',T,424,249,215,43)],size=True,floor=264)
    pair(238,[('laptop',D,288,115,273)],[('plane',W,280,314,155)],'tb',True)
    four=[82,218,358,494]
    add(242,*row('chair',N,123,155,four),*row('chair',N,301,182,tri),floor=163)
    add(243,*row('cow',W,114,171,tri),*row('cow',W,302,245,two),floor=108)
    add(247,*row('dryer',B,112,183,tri,12),*row('dryer',B,304,183,tri,12))
    add(248,*row('surfboard',T,212,381,[72,181,289,398,506]),floor=309)
    add(261,*row('clock',N,116,164,tri),*row('clock',N,309,191,two))
    add(262,*row('sheep',W,113,139,four),*row('sheep',W,302,184,tri),floor=104)
    add(264,*row('apple',R,125,139,four),*row('apple',R,296,177,tri))
    add(265,*row('kite',R,123,152,four,12),*row('kite',T,302,196,tri,-14))
    add(277,*row('cat',A,104,181,tri),*row('cat',N,306,211,two),floor=166)
    add(280,*row('hotdog',N,122,174,tri,24),*row('hotdog',N,291,236,two,24))
    return out
