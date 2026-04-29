from game import vals

x_speeds = { # blocks/second
    "0.5x": 8.4,
    "1x":   10.41667,
    "2x":   12.91667,
    "3x":   15.667,
    "4x":   19.2
}

def calc_dy_dt(speed:str,bw:int,p1:tuple,p2:tuple):
    px1,py1 = p1
    px2,py2 = p2
    x1,y1 = px1/bw, py1/bw
    x2,y2 = px2/bw, py2/bw
    xv = x_speeds[speed]
    dt = (x2-x1)/xv
    return y1-y2, dt

def calc_tv(speed:str,bw:int,p1:tuple,p2:tuple):
    dy,dt = calc_dy_dt(speed,bw,p1,p2)
    return dy/dt

def calc_g(speed:str,bw:int,p1:tuple,p2:tuple):
    """ASSUMING PLAYER Y VELOCITY = 0 AT P1"""
    dy,dt = calc_dy_dt(speed,bw,p1,p2)
    return 2*dy/dt**2

def calc_v0(speed:str,bw:int,p1:tuple,p2:tuple, a):
    dy,dt = calc_dy_dt(speed,bw,p1,p2)
    return dy/dt - 0.5*a*dt

def calc_v0_with_h(bw:int,h,a):
    return (2*a*h/bw)**0.5

'''
speed: 0.5x, 1x, 2x, 3x, 4x
bw: pixel width of one block
p1: one point on player's path
p2: another point on player's path

'''
speed = "1x"
a = vals.getG(False, "spider", speed)
bw = 124
p1 = 81,555
p2 = 578,42

val = calc_v0_with_h(bw,p1[1]-p2[1],a)
val = calc_v0(speed,bw,p1,p2,-a)
print(val)