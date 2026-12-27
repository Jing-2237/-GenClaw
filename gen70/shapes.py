"""Original SVG silhouettes in approximately 100×100 viewports."""
ink='#253140'
paper='#f8f6ea'
steel='#a7b4b9'
glass='#c0dfeb'
leaf='#41844a'

def fill(c):
    return '' if c is None else f' fill="{c}"'
def p(d,c=None):
    return f'<path d="{d}"{fill(c)}/>'
def r(x,y,w,h,k=2,c=None):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{k}"{fill(c)}/>'
def e(x,y,a,b=None,c=None):
    return f'<ellipse cx="{x}" cy="{y}" rx="{a}" ry="{a if b is None else b}"{fill(c)}/>'
def l(d,w=2,c=ink):
    return f'<path d="{d}" stroke="{c}" fill="none" stroke-width="{w}"/>'
def draw(obj,c):
    if obj=='umbrella':
        return l('M50 7V81Q50 97 62 88L65 82',4)+p('M3 47Q7 20 50 11Q90 17 97 47Q84 40 73 47Q60 40 50 47Q38 40 26 47Q14 40 3 47Z')+l('M26 47Q28 20 50 11Q74 20 73 47M50 12V45')
    if obj=='cat':
        return l('M63 83Q96 89 84 58',10,c)+e(51,63,25,30)+p('M18 7L34 18Q46 15 59 18L75 7L72 36Q70 55 47 55Q20 54 20 36Z')+e(34,34,3,4,ink)+e(58,34,3,4,ink)+p('M42 41H50L46 45Z','#d79887')+l('M33 41L13 36M33 44L14 47M61 41L82 36M61 44L81 47M41 88V70M56 88V70',1.5)+e(38,90,10,4)+e(57,90,10,4)
    if obj=='glass':
        return e(50,89,25,4)+r(47,52,6,36)+p('M26 8H74C80 40 81 58 50 59Q15 57 26 8Z')+e(50,9,24,4)+l('M34 17Q28 41 40 48',3,paper)
    if obj=='boat':
        return p('M19 56L31 31H69L82 56Z')+p('M35 36H47V48H28ZM53 36H66L74 48H53Z',glass)+p('M3 52H97L77 77H19Z')+l('M12 63H87',3,paper)+l('M48 31V17H59')
    if obj=='broccoli':
        return p('M38 94L39 65L13 40L23 34L42 49V25H56V50L78 30L88 45L61 68L64 94Z','#97c967')+e(50,23,21,17)+e(27,35,19,20)+e(72,35,21,19)+e(51,38,21,21)
    if obj=='glove':
        return p('M32 84L10 54Q3 30 14 36L29 49L14 22Q12 12 24 15L41 40L34 11Q37 2 47 10L55 36L57 12Q65 5 70 15L68 40L78 24Q92 18 90 37L84 64L66 85Z')+r(31,79,37,14,5)+l('M28 49Q43 70 65 48M69 43L81 50M68 48L78 57M42 85H56',3)
    if obj=='chair':
        return l('M20 51V95M77 51V95M12 58V89M68 58V89',5,c)+r(14,9,61,41,6)+p('M14 47H75L89 64H26Z')+r(26,64,63,6)+l('M28 66V96M86 67V96',5,c)
    if obj=='bottle':
        return p('M38 10H62V33Q71 37 71 47V88Q71 94 63 94H36Q29 94 29 88V47Q29 36 38 33Z')+r(36,6,28,10)+l('M38 47V80',3,paper)
    if obj=='vase':
        return p('M32 10H68Q51 43 76 52Q91 65 69 91H30Q8 65 24 52Q49 43 32 10Z')+e(50,10,18,4,steel)
    if obj=='microwave':
        return r(4,20,92,61,5)+r(11,28,58,45,3,ink)+r(16,33,48,35,1,'#53606b')+r(75,29,14,9,1,ink)+e(82,52,6,6,steel)+e(82,68,6,6,steel)
    if obj=='cup':
        return e(74,50,20,20)+e(74,50,13,12,paper)+p('M11 22H75L72 67Q71 83 42 83Q15 83 14 67Z')+e(43,22,32,6)+l('M22 36L23 63',3,paper)
    if obj=='suitcase':
        return r(38,7,24,20,3,steel)+e(28,91,5,5,ink)+e(72,91,5,5,ink)+r(16,20,68,68,8)+l('M28 20V88M72 20V88',4)+r(39,43,22,14,1,paper)
    if obj=='light':
        return r(46,73,8,24,2,steel)+r(24,4,52,76,7)+''.join(e(50,19+23*i,10,10,k) for i,k in enumerate(('#d84845','#f8ca38','#449d5c')))
    if obj=='orange':
        return e(50,53,43,41)+p('M49 16Q44 1 23 6Q30 20 49 16Z',leaf)+l('M49 17L52 8')+l('M20 38L19 43M24 29L22 33',3,paper)
    if obj=='elephant':
        return r(37,52,11,37,2)+r(73,53,12,37,2)+e(59,47,35,30)+r(26,53,13,36,2)+r(64,54,12,35,2)+e(26,38,20,21)+p('M9 41L6 83Q2 95 23 90L23 84H15L23 52Z')+e(35,40,14,18)+e(14,38,2,2,paper)+p('M18 52L7 67Q21 65 25 52Z',paper)+l('M88 33Q99 52 96 66',2,c)
    if obj=='bowl':
        return p('M4 35H96Q91 79 49 79Q9 79 4 35Z')+e(50,35,46,11)+e(50,35,40,8,'#cdd8dc')
    if obj=='bench':
        return l('M15 39V80M85 39V80M6 56V84M94 56V84',5)+r(11,19,78,27,1)+p('M12 48H88L98 62H2Z')+l('M11 27H89M11 36H89M9 55H93',1)
    if obj=='sign':
        return r(46,48,8,50,1,steel)+p('M37 3H63L79 19V44L63 60H37L21 44V19Z')+l('M37 7H63L75 19V44L63 56H37L25 44V19Z',2,paper)+l('M37 25H30V31H37V37H30M39 25H47M43 25V37M50 25H57V37H50ZM61 37V25H68V31H61',2)
    if obj=='tie':
        return p('M35 6H65L58 25H42Z M42 25H58L70 75L50 96L31 75Z')+l('M43 26L53 34',1)
    if obj=='sink':
        return r(4,30,92,53,7)+e(50,55,37,20)+e(50,57,5,4,steel)+p('M45 31V16Q50 8 56 16V42H49V22H48V31Z',steel)+r(25,24,11,9,1,steel)+r(66,24,11,9,1,steel)
    if obj=='mouse':
        return r(18,6,64,88,29)+l('M50 6V43M19 43H81',2,steel)+r(47,18,6,15,3,steel)
    if obj=='oven':
        return r(13,8,74,86,3)+r(21,37,58,47,4,ink)+r(26,45,48,33,2,'#4b5861')+r(20,27,60,4,2,steel)+''.join(e(i,18,4,4,steel) for i in (25,42,58,75))
    if obj=='giraffe':
        return p('M17 97V62L55 56L64 15H78L70 58L66 96H60L57 72H29L24 97Z')+e(75,16,15,7)+l('M68 11L66 4M75 11L76 4M18 63L8 75',3,c)+e(77,14,2,2,ink)+''.join(e(i,j,3,4,'#273c91') for i,j in [(65,36),(61,48),(68,25),(36,64),(49,63)])
    if obj=='tv':
        return r(42,65,16,18)+r(26,81,48,5)+r(3,15,94,59,4)+r(11,22,78,43,2,'#344458')+l('M26 50L47 30M34 55L47 42',2,steel)
    if obj=='bear':
        return e(28,22,12)+e(72,22,12)+e(50,65,27,24)+e(21,61,11,18)+e(79,61,11,18)+e(31,83,14,10)+e(69,83,14,10)+e(50,35,26,22)+e(50,42,12,8,steel)+e(40,30,3,3,paper)+e(60,30,3,3,paper)+e(50,38,4,3,ink)
    if obj=='ball':
        return e(50,50,44)+l('M8 39Q54 65 93 44M39 8Q66 48 46 94M17 21Q37 35 12 71M80 19Q60 30 83 77',2)
    return more(obj,c)

def more(obj,c):
    if obj=='cow':
        return l('M8 43L4 68',2)+r(13,49,9,36,2)+r(24,51,8,35,2)+r(57,51,9,35,2)+r(68,49,9,35,2)+r(8,31,72,35,15,paper)+p('M27 31L48 31L52 49Q45 61 32 54L21 45Z M8 51L16 53L22 66L13 62Z M63 31L76 44L63 54L56 39Z',ink)+p('M71 32L61 16L75 24H89L97 17L94 34Z',paper)+e(80,40,15,17,paper)+e(80,49,15,8,'#ebbaa7')+e(74,36,2,2,ink)+e(86,36,2,2,ink)+e(74,49,2,2,ink)+e(86,49,2,2,ink)
    if obj=='bag':
        return l('M28 48Q31 1 50 10Q70 2 73 48',6,c)+p('M17 35H83L94 88H6Z')+r(39,43,22,8,2,'#d8b567')+l('M15 53H85',1.5)
    if obj=='plane':
        return p('M3 48L3 22H10L23 42H76L92 48Q101 55 86 59H25Z M59 41L29 9H40L78 41Z M57 51L28 86H42L79 51Z')+l('M14 48H43',2,'#287baf')+p('M76 44L88 48H75Z',ink)+''.join(e(i,47,1.5,2,ink) for i in range(23,68,7))
    if obj in ('zebra','horse'):
        base=p('M6 52Q11 29 23 33H58L72 15L89 20L97 37L91 43L79 38L70 56L76 88H69L59 61L31 63L27 88H20L19 60L13 85H7L12 57Z')+p('M72 18L72 7L81 16L89 10L88 23Z')+l('M15 38Q1 39 5 68M56 33L69 14',4)+e(84,26,2,2,ink)+l('M55 61L52 85',5,c)
        if obj=='zebra': base+=l('M14 42L21 56M20 36L30 62M30 35L40 60M43 35L48 59M56 35L57 59M63 30L74 40M68 24L78 32M74 20L79 25M25 70H20M26 77H21M65 70H71M67 78H73',4)
        return base
    if obj=='apple':
        return p('M49 21C89 3 101 53 76 85Q65 98 49 90Q31 99 20 81C-3 48 15 4 49 21Z')+p('M52 16Q54 2 79 5Q65 20 52 16Z',leaf)+l('M50 25L44 7',4,NUT)+l('M23 44Q24 32 32 30',4,paper)
    if obj=='carrot':
        return p('M13 91Q22 35 51 25Q81 22 75 49Q68 77 13 91Z')+p('M64 29L64 5L75 17L90 7L82 25L96 30L74 41Z',leaf)+l('M31 52L42 61M45 38L53 45M51 75L45 69',2)
    if obj=='book':
        return p('M17 17H86V85H17Q9 82 17 72Z')+r(14,72,69,9,2,paper)+r(12,14,74,57,4)+l('M23 15V70')+r(34,30,41,13,1,paper)
    if obj=='surfboard':
        return p('M50 4C70 18 69 68 60 96H40Q21 30 50 4Z')+l('M50 7V94M36 39H64',2,paper)
    if obj=='ski':
        return p('M42 95L42 13Q42 3 56 3L57 94Z')+r(40,40,19,9,2,ink)+r(40,57,19,10,2,steel)+l('M43 23H56M43 29H56',3,paper)
    if obj=='brush':
        return r(9,55,86,7,3)+r(7,49,35,11,3)+''.join(l(f'M{i} 49V36',3,paper) for i in range(9,42,4))+l('M45 54L60 57',2)
    if obj=='sandwich':
        return p('M4 48L51 24L95 45V70L9 77Z')+p('M4 48L51 24L95 45L55 61Z')+l('M8 58L53 68L93 57',4,leaf)+l('M8 66L52 73L93 64',4,'#bc5443')
    if obj=='disc':
        return e(50,51,46,35)+e(50,51,37,27)+l('M28 34Q51 23 69 33',2,paper)
    if obj=='knife':
        return p('M5 36H62V62Q19 62 5 36Z')+r(60,34,36,15,4)+e(68,41,2,2,steel)+e(87,41,2,2,steel)
    if obj=='clock':
        return e(50,50,46)+e(50,50,37,37,paper)+l('M50 19V23M81 50H77M50 81V77M19 50H23M30 34L50 50L63 39',3)+e(50,50,3,3,ink)
    if obj=='table':
        return r(13,35,6,51)+r(80,35,6,51)+r(29,27,5,42)+r(67,27,5,42)+p('M4 40L20 18H80L96 40V46H4Z')+l('M5 40H95')
    if obj=='snowboard':
        return r(4,35,92,30,13)+r(31,34,10,32,3,ink)+r(61,34,10,32,3,ink)+l('M32 50H40M62 50H70',4,paper)
    if obj=='spoon':
        return r(29,47,68,7,3)+e(23,50,20,15)+l('M10 50Q13 41 23 41',2,paper)
    if obj=='skate':
        return e(25,62,7,7,ink)+e(75,62,7,7,ink)+p('M3 39L15 44H84L97 39Q96 54 82 54H19Q6 55 3 39Z')+l('M21 46H79',1,paper)
    if obj=='toilet':
        return r(11,12,26,49,4)+r(8,10,32,6,2)+p('M12 50H90Q93 71 62 76L70 91H21L27 71Z')+e(53,50,40,9)+e(53,50,32,6,glass)+l('M28 22H33')
    if obj=='dog':
        return e(50,65,24,26)+l('M69 77Q87 67 88 51',7,c)+e(50,34,26,24)+e(24,34,9,20)+e(76,34,9,20)+e(40,32,3,3,ink)+e(60,32,3,3,ink)+e(50,41,6,4,ink)+l('M50 44Q51 55 60 48M50 44Q50 55 41 48')+e(38,88,10,6)+e(62,88,10,6)
    if obj=='cake':
        return r(8,31,84,48,9)+e(50,77,41,11)+e(50,31,42,13)+l('M9 57Q17 68 26 57Q36 67 43 57Q50 68 61 57Q70 68 79 57Q85 66 91 57',6,paper)+e(50,24,9,8,'#cf2e43')+l('M50 18L58 9',2,leaf)
    if obj=='moto':
        return e(20,69,16,16,ink)+e(20,69,10,10,steel)+e(81,69,16,16,ink)+e(81,69,10,10,steel)+p('M6 42L38 46Q50 34 65 40L72 45L52 70H37Z')+l('M21 70H48M82 68L63 25H55',5)+r(11,39,29,7,3,ink)+p('M65 26L79 21L86 39L77 48L61 41Z')+e(81,35,5,5,paper)
    if obj=='sheep':
        return l('M25 56V84M39 58V84M59 55V84M71 56V84',6)+p('M13 40Q4 29 23 25Q26 16 41 22Q55 14 62 23Q80 16 84 39Q94 50 80 60Q73 74 57 67Q43 75 32 66Q11 70 12 56Q3 47 13 40Z')+e(79,45,14,18,'#49505b')+e(66,34,7,4,ink)+e(91,34,7,4,ink)+e(74,42,2,2,paper)+e(85,42,2,2,paper)
    if obj=='banana':
        return p('M5 33L10 25Q40 75 83 24L89 13L95 16Q77 102 12 62Z')+l('M12 36Q60 91 87 29',2,paper)+l('M88 14L95 17M7 32L11 26',4,NUT)
    if obj=='toaster':
        return r(9,25,78,55,9)+r(7,74,82,7,2,ink)+r(18,22,58,11,5)+l('M24 27H69M89 43V69',3)+r(85,42,12,5,2,ink)+e(69,60,7,7,steel)
    if obj=='kite':
        return p('M41 4L85 28L52 71L12 35Z')+l('M41 5L52 71Q48 85 64 85L71 94M13 35L85 28')+p('M46 73L56 83L56 71L46 81Z')
    if obj=='hotdog':
        return r(9,26,82,50,22,c if c=='#f77b12' else '#dea35a')+r(3,39,94,24,12,'#e75614' if c=='#f77b12' else '#be4430')+l('M14 51L25 44L38 56L50 45L61 55L73 46L85 51',4,'#ffd546')
    return last(obj,c)
NUT='#674529'

def last(obj,c):
    if obj=='remote':
        return r(29,4,42,92,7)+e(38,14,4,4,'#cb4547')+e(50,41,12,12,steel)+e(50,41,6,6,ink)+''.join(r(x,y,5,5,1,paper) for x in (37,47,57) for y in (60,70,80))
    if obj=='sofa':
        return r(12,63,7,16,1,ink)+r(81,63,7,16,1,ink)+r(10,22,80,44,6)+r(5,45,90,27,6)+l('M50 23V57M16 57H84M16 44V72M84 44V72',2)
    if obj=='bed':
        return r(9,17,82,48,4)+r(19,23,28,18,5,paper)+r(53,23,28,18,5,paper)+p('M9 39H91L97 72H3Z',glass)+r(6,76,7,8)+r(87,76,7,8)+r(3,68,94,10)+l('M6 50H94',3,paper)
    if obj=='backpack':
        return r(38,5,24,14,4,steel)+r(16,11,68,82,20)+r(23,49,54,35,11)+r(44,27,12,10,1,NUT)+l('M24 62H76M66 63V70',2,paper)+r(10,49,9,30)+r(81,49,9,30)
    if obj=='scissors':
        return p('M22 74L71 9Q83 8 52 56Z M74 74L29 9Q16 8 45 56Z',steel)+e(31,76,14,16)+e(69,76,14,16)+e(31,76,8,10,paper)+e(69,76,8,10,paper)+e(50,51,4,4,ink)
    if obj=='fork':
        return r(47,28,7,68,3)+r(32,25,36,12,4)+''.join(l(f'M{i} 25V6',4,c) for i in (33,44,56,67))
    if obj=='plant':
        return l('M50 69V12M50 55L28 32M50 42L75 20',4,leaf)+p('M45 50Q4 52 11 18Q41 17 45 50Z M50 38Q45 8 85 7Q87 37 50 38Z M51 59Q61 35 95 40Q85 65 51 59Z M48 30Q20 23 27 5Q50 2 48 30Z',leaf)+p('M19 61H81L72 96H28Z')+r(17,60,66,9)
    if obj=='train':
        return e(20,70,7,7,ink)+e(45,70,7,7,ink)+e(79,70,7,7,ink)+p('M3 31H76L97 53V68H3Z')+p('M73 34H76L91 51H73Z',glass)+''.join(r(i,37,10,13,1,glass) for i in (7,23,39,55))+l('M6 58H95',4,paper)
    if obj=='truck':
        return r(3,20,57,49)+p('M60 33H80L95 51V69H60Z')+p('M67 38H78L89 52H67Z',glass)+e(21,70,11,11,ink)+e(78,70,11,11,ink)+e(21,70,5,5,steel)+e(78,70,5,5,steel)
    if obj=='laptop':
        return r(11,11,78,54,4)+r(16,16,68,42,1,'#447b9c')+p('M11 65H89L97 86H3Z')+p('M18 68H82L88 76H12Z',ink)+r(41,78,18,5,1,steel)
    if obj=='dryer':
        return p('M27 47L42 91Q52 99 63 87L50 40Z')+p('M46 18L80 29H96V49L80 48L44 60Z')+e(31,40,25,24)+e(31,40,17,16,ink)+l('M24 30V50M31 26V54M38 30V50',2,steel)+l('M41 66L47 77',3,ink)
    raise ValueError(obj)
