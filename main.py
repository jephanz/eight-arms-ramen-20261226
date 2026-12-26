#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot - wordless procedural illustration, stdlib only."""
import math, os, struct, zlib

W = H = 1024
px = bytearray(W * H * 3)

def clamp(v): return 0 if v < 0 else 255 if v > 255 else int(v)
def mix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

def put(x, y, c, a=1.0):
    if 0 <= x < W and 0 <= y < H and a > 0:
        i = (y * W + x) * 3
        if a >= 1:
            px[i], px[i+1], px[i+2] = clamp(c[0]), clamp(c[1]), clamp(c[2])
        else:
            px[i]   = clamp(px[i]   * (1-a) + c[0] * a)
            px[i+1] = clamp(px[i+1] * (1-a) + c[1] * a)
            px[i+2] = clamp(px[i+2] * (1-a) + c[2] * a)

def vgrad(top, bottom):
    for y in range(H):
        c = mix(top, bottom, y / (H - 1))
        row = bytes((clamp(c[0]), clamp(c[1]), clamp(c[2]))) * W
        px[y*W*3:(y+1)*W*3] = row

def span(y, x0, x1, c, a=1.0):
    x0, x1 = max(0, int(x0)), min(W, int(x1))
    if x1 <= x0 or not (0 <= y < H): return
    i = (y * W + x0) * 3
    if a >= 1:
        px[i:i+(x1-x0)*3] = bytes((clamp(c[0]), clamp(c[1]), clamp(c[2]))) * (x1-x0)
    else:
        ia = 1 - a
        cr, cg, cb = c[0]*a, c[1]*a, c[2]*a
        for j in range(i, i+(x1-x0)*3, 3):
            px[j]   = int(px[j]*ia + cr)
            px[j+1] = int(px[j+1]*ia + cg)
            px[j+2] = int(px[j+2]*ia + cb)

def rect(x0, y0, x1, y1, c, a=1.0):
    for y in range(max(0,int(y0)), min(H,int(y1))):
        span(y, x0, x1, c, a)

def ellipse(cx, cy, rx, ry, c, a=1.0, rot=0.0):
    if rot == 0.0:  # fast scanline spans
        for y in range(max(0,int(cy-ry)), min(H,int(cy+ry)+1)):
            t = (y - cy) / ry
            if abs(t) < 1:
                dx = rx * math.sqrt(1 - t*t)
                span(y, cx-dx, cx+dx, c, a)
        return
    r = max(rx, ry) + 2
    cs, sn = math.cos(rot), math.sin(rot)
    for y in range(max(0,int(cy-r)), min(H,int(cy+r)+1)):
        for x in range(max(0,int(cx-r)), min(W,int(cx+r)+1)):
            dx, dy = x - cx, y - cy
            u = (dx*cs + dy*sn) / rx
            v = (-dx*sn + dy*cs) / ry
            if u*u + v*v <= 1:
                put(x, y, c, a)

def circle(cx, cy, r, c, a=1.0): ellipse(cx, cy, r, r, c, a)

def capsule(x0, y0, x1, y1, r, c, a=1.0):
    lo_x, hi_x = int(min(x0,x1)-r-2), int(max(x0,x1)+r+3)
    lo_y, hi_y = int(min(y0,y1)-r-2), int(max(y0,y1)+r+3)
    vx, vy = x1-x0, y1-y0
    L2 = vx*vx + vy*vy or 1
    for y in range(max(0,lo_y), min(H,hi_y)):
        for x in range(max(0,lo_x), min(W,hi_x)):
            t = max(0.0, min(1.0, ((x-x0)*vx + (y-y0)*vy) / L2))
            d = math.hypot(x-(x0+vx*t), y-(y0+vy*t))
            if d <= r:
                put(x, y, c, a * min(1.0, (r-d)*0.9 + 0.4))

def bez(p0, p1, p2, p3, n=42):
    pts = []
    for i in range(n+1):
        t = i/n; s = 1-t
        pts.append((s**3*p0[0]+3*s*s*t*p1[0]+3*s*t*t*p2[0]+t**3*p3[0],
                    s**3*p0[1]+3*s*s*t*p1[1]+3*s*t*t*p2[1]+t**3*p3[1]))
    return pts

def stroke(pts, r0, r1, c, a=1.0):
    # stamp scanline circles along the path: fast and smooth enough
    total = sum(math.hypot(pts[i+1][0]-pts[i][0], pts[i+1][1]-pts[i][1])
                for i in range(len(pts)-1)) or 1
    step = max(2.5, min(r0, r1) * 0.42)
    done = 0.0
    for i in range(len(pts)-1):
        x0, y0 = pts[i]; x1, y1 = pts[i+1]
        seg = math.hypot(x1-x0, y1-y0)
        n = max(1, int(seg / step))
        for k in range(n):
            t = k / n
            g = (done + seg * t) / total
            circle(x0+(x1-x0)*t, y0+(y1-y0)*t, r0+(r1-r0)*g, c, a)
        done += seg
    circle(pts[-1][0], pts[-1][1], r1, c, a)

def poly(pts, c, a=1.0):
    ys = [p[1] for p in pts]; xs = [p[0] for p in pts]
    for y in range(max(0,int(min(ys))), min(H,int(max(ys))+1)):
        nodes = []
        for i in range(len(pts)):
            x0,y0 = pts[i]; x1,y1 = pts[(i+1)%len(pts)]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y-y0)/(y1-y0)*(x1-x0))
        nodes.sort()
        for i in range(0, len(nodes)-1, 2):
            for x in range(max(0,int(nodes[i])), min(W,int(nodes[i+1])+1)):
                put(x, y, c, a)

def steam(cx, cy, scale, phase):
    pts = [(cx + math.sin(phase + t*5.2)*26*scale*(0.4+t), cy - t*190*scale)
           for t in [i/36 for i in range(37)]]
    stroke(pts, 13*scale, 5*scale, (255,246,230), 0.30)
    stroke(pts, 6*scale, 2.5*scale, (255,252,244), 0.35)

def bowl(cx, cy, s, body, rim=(250,240,220)):
    ellipse(cx, cy+34*s, 78*s, 16*s, (60,30,20), 0.35)          # shadow
    poly([(cx-92*s,cy),(cx+92*s,cy),(cx+58*s,cy+58*s),(cx-58*s,cy+58*s)], body)
    ellipse(cx, cy+56*s, 58*s, 14*s, body)
    rect(cx-34*s, cy+62*s, cx+34*s, cy+72*s, body)
    ellipse(cx, cy, 92*s, 24*s, rim)
    ellipse(cx, cy, 80*s, 19*s, (244,176,74))                    # broth
    for dx,dy,r in [(-38,-3,15),(28,4,13),(2,-7,11)]:           # noodle swirls
        ellipse(cx+dx*s, cy+dy*s, r*s, r*0.42*s, (255,222,130))
        ellipse(cx+dx*s, cy+dy*s, r*0.55*s, r*0.24*s, (244,176,74))
    ellipse(cx-52*s, cy+2*s, 17*s, 10*s, (255,250,238))          # egg
    circle(cx-52*s, cy+1*s, 7*s, (250,166,40))
    for dx in (48, 62, 36):                                      # greens
        ellipse(cx+dx*s, cy-4*s, 9*s, 5*s, (74,160,84), 1, 0.5)
    ellipse(cx-30*s, cy+34*s, 34*s, 9*s, (255,255,255), 0.20)    # sheen

# ---------- palette ----------
INK    = (62,32,34)
CORAL  = (244,116,92)
CORAL_D= (214,82,74)
CREAM  = (255,240,214)
WOOD   = (146,86,48)
WOOD_D = (104,58,34)

vgrad((66,44,58), (122,62,44))
# warm glow behind chef
for r,a in [(520,0.10),(420,0.12),(320,0.14)]:
    circle(512, 430, r, (255,176,92), a)

# back wall planks + shelves
for x in range(0, 1024, 128):
    rect(x, 0, x+4, 700, (0,0,0), 0.13)
for sy in (150, 268):
    rect(36, sy, 360, sy+14, WOOD_D); rect(664, sy, 988, sy+14, WOOD_D)
    for i in range(4):
        bx = 78 + i*76
        bowl(bx, sy-34, 0.34, [(52,110,140),(190,70,60),(70,140,110),(220,150,60)][i])
        bowl(706 + i*76, sy-34, 0.34, [(220,150,60),(70,140,110),(190,70,60),(52,110,140)][i])
# hanging lanterns
for lx, col in [(150,(238,84,64)),(512,(250,176,64)),(874,(238,84,64))]:
    capsule(lx, 0, lx, 52, 3, INK)
    ellipse(lx, 96, 52, 46, col)
    ellipse(lx, 96, 30, 44, (255,220,150), 0.55)
    for k in (-26, 0, 26):
        stroke(bez((lx+k,58),(lx+k*1.25,84),(lx+k*1.25,110),(lx+k,134),20), 2.5, 2.5, (120,40,34), 0.6)
    rect(lx-16, 44, lx+16, 56, WOOD_D); rect(lx-16, 136, lx+16, 148, WOOD_D)
    capsule(lx, 148, lx, 178, 3, (250,200,90)); circle(lx, 186, 7, (250,200,90))
    circle(lx, 96, 120, (255,190,100), 0.10)

# noren curtain strips at sides
for x0 in (0, 928):
    for i in range(3):
        rect(x0+i*32, 190, x0+i*32+28, 430, (44,96,110) if i%2==0 else (36,82,96))
        circle(x0+i*32+14, 300, 10, CREAM, 0.85)

# ---------- tentacles (behind body, tips return in front later) ----------
arms = [
    # left upper: ladle over pot
    (bez((408,520),(250,470),(170,540),(196,650)), 34, 20),
    # left mid: holding bowl out
    (bez((400,590),(240,600),(140,660),(128,760)), 32, 19),
    # left lower: chopping / greens
    (bez((420,660),(300,760),(260,830),(330,880)), 30, 18),
    # right upper: chopsticks lifting noodles
    (bez((616,520),(780,450),(870,500),(842,610)), 34, 20),
    # right mid: serving bowl
    (bez((624,590),(790,600),(890,660),(896,760)), 32, 19),
    # right lower: wiping / bell
    (bez((604,660),(720,760),(770,830),(700,880)), 30, 18),
    # far left curl waving a fan
    (bez((430,470),(300,340),(180,300),(120,380)), 28, 16),
    # far right curl ringing / pointing at menu board shape (blank)
    (bez((594,470),(730,340),(850,300),(904,380)), 28, 16),
]
for pts, r0, r1 in arms:
    stroke(pts, r0+7, r1+7, INK, 0.9)
    stroke(pts, r0, r1, CORAL)
    stroke([(x-6,y-9) for x,y in pts], r0*0.45, r1*0.45, (255,170,140), 0.8)
    for i in range(6, len(pts)-4, 7):  # suckers
        x, y = pts[i]
        circle(x+8, y+12, 7, (255,214,190), 0.9)
        circle(x+8, y+12, 3.5, CORAL_D, 0.9)

# ---------- body / head ----------
ellipse(512, 640, 168, 150, CORAL_D)                 # lower body
ellipse(512, 470, 196, 208, INK)                     # outline mass
ellipse(512, 462, 186, 198, CORAL)
ellipse(512, 500, 150, 150, (250,140,110), 0.65)     # belly light
for dx,dy,r in [(-120,-120,16),(128,-96,12),(-148,-30,10),(150,-8,14),(96,-168,10)]:
    circle(512+dx, 462+dy, r, CORAL_D, 0.55)         # spots
# apron
poly([(424,600),(600,600),(640,800),(384,800)], (250,244,228))
poly([(424,600),(600,600),(612,660),(412,660)], (238,226,200))
poly([(470,600),(554,600),(512,640)], CORAL)  # apron V-neck opening
circle(512, 712, 34, (238,84,64)); circle(512, 712, 24, (250,244,228))
ellipse(512, 706, 15, 6, (244,176,74))               # tiny bowl emblem, no letters

# headband (hachimaki) curved over the dome, knot + tails at the side
band = [(512 + 182*math.sin(t), 466 - 190*math.cos(t)) for t in [(-1.18 + i*0.05) for i in range(48)]]
stroke(band, 19, 19, (250,246,236))
stripe = [(512 + 182*math.sin(t), 484 - 190*math.cos(t)) for t in [(-1.10 + i*0.05) for i in range(45)]]
stroke(stripe, 7, 7, (238,84,64))
circle(512, 282, 15, (238,84,64))
stroke(bez((688,392),(762,372),(796,424),(776,492)), 14, 10, (250,246,236))
stroke(bez((676,414),(738,420),(766,468),(730,522)), 12, 9, (238,84,64))
circle(688, 398, 19, (250,246,236))

# face: focused, determined
for ex in (438, 586):
    ellipse(ex, 452, 40, 46, (255,252,246))
    circle(ex+ (6 if ex<512 else -6), 460, 19, INK)
    circle(ex+ (12 if ex<512 else 0), 452, 6.5, (255,255,255))
# stern brows angled in
stroke(bez((392,402),(430,388),(462,398),(478,414),16), 11, 9, INK)
stroke(bez((632,402),(594,388),(562,398),(546,414),16), 11, 9, INK)
# small determined mouth + sweat of effort
ellipse(512, 550, 21, 15, INK)                       # open effort "o"
ellipse(512, 557, 13, 7, (238,110,110))
ellipse(392, 520, 34, 20, (250,140,120), 0.75)
ellipse(632, 520, 34, 20, (250,140,120), 0.75)
for sx, sy in [(318,430),(706,430),(352,356)]:
    ellipse(sx, sy, 11, 17, (150,220,240), 0.95)
    circle(sx-3, sy-5, 4, (255,255,255), 0.9)

# ---------- counter ----------
rect(0, 792, 1024, 1024, WOOD)
rect(0, 792, 1024, 826, (178,112,62))
for x in range(0, 1024, 146):
    rect(x, 826, x+5, 1024, WOOD_D, 0.7)
rect(0, 826, 1024, 834, WOOD_D, 0.6)
ellipse(512, 800, 470, 26, (255,210,140), 0.25)

# big stock pot left-of-centre on burner
ellipse(300, 812, 128, 22, (40,24,20), 0.45)
poly([(196,668),(404,668),(388,800),(212,800)], (88,96,108))
ellipse(300, 800, 88, 18, (70,78,90))
ellipse(300, 668, 104, 28, (150,160,175))
ellipse(300, 668, 90, 22, (244,176,74))
for dx,dy in [(-46,-4),(8,5),(52,-3),(-12,-8)]:
    ellipse(300+dx, 668+dy, 20, 7, (255,222,130))
    circle(300+dx+16, 664+dy, 6, (255,246,220), 0.8)   # bubbles
capsule(196, 700, 162, 690, 10, (70,78,90)); capsule(404, 700, 438, 690, 10, (70,78,90))
ellipse(262, 736, 46, 12, (255,255,255), 0.22)
steam(258, 640, 1.15, 0.4); steam(330, 636, 0.95, 2.6)

# noodle lift right: chopsticks + dangling noodles over bowl
bowl(828, 742, 0.92, (52,110,140))
for i, dx in enumerate(range(-44, 52, 12)):
    pts = [(828+dx+math.sin(t*9+i)*7, 560+t*176) for t in [j/24 for j in range(25)]]
    stroke(pts, 4.5, 4.5, (255,222,130))
ellipse(828, 560, 58, 18, (255,222,130))
capsule(790, 566, 902, 470, 7, WOOD_D); capsule(842, 572, 928, 500, 7, WOOD_D)
steam(828, 716, 0.8, 1.4)

# ladle in left arm over pot + pouring broth arc
capsule(196, 650, 286, 596, 8, WOOD_D)
ellipse(300, 592, 34, 16, (150,160,175)); ellipse(300, 590, 27, 11, (244,176,74))
stroke(bez((318,600),(330,632),(322,652),(306,664),18), 5, 4, (250,196,96), 0.9)

# bowls being served / waiting on counter
bowl(128, 742, 0.9, (190,70,60)); steam(128, 716, 0.75, 4.0)
bowl(560, 820, 0.78, (70,140,110)); steam(560, 796, 0.6, 0.9)
# chopping board + greens + knife (left lower arm zone)
rect(238, 856, 430, 892, (196,140,84)); rect(238, 856, 430, 866, (220,168,110))
for i in range(7):
    ellipse(272+i*22, 850-(i%2)*8, 15, 9, (74,160,84), 1, 0.4)
poly([(330,884),(452,842),(458,856),(348,896)], (190,200,212))
capsule(452, 850, 502, 876, 10, WOOD_D)
# service bell on the counter top, right tentacle tip reaching for it
ellipse(688, 802, 54, 12, (60,34,22), 0.4)
ellipse(688, 786, 44, 34, (250,200,90)); rect(644, 786, 732, 800, (250,200,90))
rect(638, 798, 738, 808, (220,160,60)); circle(688, 748, 9, (220,160,60))
ellipse(670, 776, 15, 9, (255,246,200), 0.8)
circle(700, 880, 1, CORAL)  # (tip marker replaced below)
for ang in (-0.9,-0.45,0,0.45,0.9):  # ring sparkle
    x0,y0 = 688+math.sin(ang)*58, 772-math.cos(ang)*46
    capsule(x0, y0, x0+math.sin(ang)*18, y0-math.cos(ang)*18, 4, (255,226,140))

# fan in far-left curl, blank menu board shape right (no writing)
for i in range(5):
    ang = -0.7 + i*0.35
    poly([(120,380),(120+math.sin(ang)*120,380-math.cos(ang)*120),
          (120+math.sin(ang+0.3)*120,380-math.cos(ang+0.3)*120)],
         (250,220,170) if i%2==0 else (238,120,90))
circle(120, 380, 13, WOOD_D)
rect(856, 300, 972, 452, WOOD_D); rect(868, 312, 960, 440, (250,240,214))
for i, col in enumerate([(238,84,64),(244,176,74),(74,160,110)]):
    bowl(914, 348+i*40, 0.30, col)

# happy customer silhouettes at counter corners (cat + fish-bowl buddy)
ellipse(84, 972, 66, 58, (52,44,66))
poly([(38,936),(52,884),(82,922)], (52,44,66)); poly([(92,922),(122,884),(132,940)], (52,44,66))
ellipse(62, 966, 9, 13, (255,220,150)); ellipse(108, 966, 9, 13, (255,220,150))
stroke(bez((70,996),(84,1006),(98,996),(104,988),12), 4, 4, (255,220,150))
ellipse(944, 976, 62, 54, (44,84,96))
poly([(990,950),(1030,918),(1028,986)], (44,84,96))
circle(926, 966, 10, (255,255,255)); circle(928, 966, 5, INK)
ellipse(900, 994, 13, 8, (250,150,130))

# floating sparkles / warmth dust
for sx, sy, r in [(210,240,7),(800,210,6),(452,180,5),(620,150,7),(120,560,5),(920,560,6),(512,120,5)]:
    capsule(sx-r*2, sy, sx+r*2, sy, 3.5, (255,226,140), 0.9)
    capsule(sx, sy-r*2, sx, sy+r*2, 3.5, (255,226,140), 0.9)

# vignette
for i in range(90):
    a = 0.16 * (1 - i/90)
    rect(0, i, 1024, i+1, (30,16,20), a*0.5)
    rect(0, 1023-i, 1024, 1024-i, (30,16,20), a)

def save(path):
    raw = b''.join(b'\x00' + bytes(px[y*W*3:(y+1)*W*3]) for y in range(H))
    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, 9))
           + chunk(b'IEND', b''))
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'wb') as f: f.write(png)

if __name__ == '__main__':
    try:
        save('/output/entry.png')
    except OSError:
        save(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'entry.png'))
