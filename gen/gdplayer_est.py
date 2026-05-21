from gen import vals
from gen.gdlevel import GDLevel
import numpy as np, math
from dataclasses import dataclass
import copy





def calc_y_after_t(y0:float, vy0:float, a:float, dt:float):
    return y0 + vy0*dt + 0.5*a*dt**2




class GDPlayerEstimate:
    """Estimates player position with kinematics"""

    def __init__(self, level:GDLevel):#, click_t0:float):
        self.level = level
        self.reset()
        
    def reset(self):
        self.t = 0 
        self.x = 0 
        self.y = self.level.start_y
        
        self.vy = 0
        self.gsign = self.level.start_gsign
        
        self.gamemode = self.level.start_gamemode
        self.speed = self.level.start_speed
        self.isHolding = False
        self.isMini = self.level.start_isMini
        self.isOnPlatform = False
        self.isDead = False
        
        self.floor_y = 0
        self.ceiling_y = None

        self.vx = vals.getSpeedBPS(self.level.start_speed)
        self.width = self.getWidth()
        if self.gamemode=="wave":
            self.ay = 0
            self.vy = -self.gsign * self.vx
        else:
            self.ay = -self.gsign * self.getG()
        
        # self.state_changes = [PlayerStateChange(0, self.x, self.y, self.vx, self.vy, self.ay, self.width, 0,0,0,0, True, False)]
        self.state_changes = [PlayerStateChange(copy.deepcopy(self), 0,0,0,0, True, False)]
        self.spider_teleports = []
    

    def getG(self): return vals.getG(self.isMini,self.gamemode,self.speed)
    def getWidth(self): return vals.getPlayerWidth(self.gamemode,self.isMini)
    def getJumpYV(self): return vals.getPlayerJumpYV(self.isMini,self.gamemode,self.speed)
    def getTerminalVelocity(self): return vals.getTerminalYVelocity(self.isMini,self.gamemode,self.speed)

    def getGWithSign(self): return -self.gsign * self.getG()

    #####################
    ## HELPERS FOR ENV ##
    #####################

    def calcTimeUntilVyIs0(self):
        return -self.vy/self.ay
    
    def calc_y_kinematic(self, dt):
        return self.y + self.vy*dt + 0.5*self.ay*dt**2

    def calc_t_until_dy(self, dy:float):
        """returns the amount of time (seconds) until the player's y position changes by `dy`"""
        discr = self.vy**2 + 2*self.ay*dy
        if discr<0: return None
        # if self.ay==0: 
        #     return 0 if dy==0 else None
        if self.ay == 0:
            if dy == 0: return 0
            if self.vy == 0: return None
            t = dy / self.vy
            return t if t >= 0 else None
        # if self.gsign*self.vy<0 and self.gsign*dy>0: return None
        t = ( -self.vy + np.sign(self.ay) * ( discr )**0.5 ) / self.ay
        assert isinstance(t, float)
        if t<0: return None
        # assert t>=0, f"( {-self.vy} + {np.sign(self.ay)} * ( {self.vy}**2 + 2*{self.ay}*{dy} )**0.5 ) / {self.ay} = {t}"
        return t

    def calc_t_until_floor(self):
        """returns the amount of time (seconds) until the bottom of `player`'s hitbox will touch the floor"""
        return self.calc_t_until_dy(-self.y + self.width/2)
    
    def will_hit_floor(self, dt):
        """returns whether or not the bottom of `player`'s hitbox will touch the floor within the next `dt` seconds"""
        if self.ay > 0 and self.vy < 0:
            min_t = -self.vy/self.ay
            if self.calc_y_kinematic(min_t) < self.width/2:
                return True

        tuf = self.calc_t_until_floor()
        return tuf is not None and tuf < dt
    
    def will_reach_dy(self, dt, dy):
        """returns whether or not the player's y position will change by `dy` blocks within the next `dt` seconds"""
        tud = self.calc_t_until_dy(dy)
        # print(f"dt={dt}, dy={dy}, willReachDY={tud is not None and tud < dt}")
        return tud is not None and tud < dt
    
    def calc_dy_traveled(self):
        """returns the difference between the player's y position at its last trajectory change and its current y position"""
        return self.y - self.getLastJumpY()
    
    
    def fall_by(self, dy:float):
        # if self.gamemode not in {"ship"}:
        #     assert self.gsign*self.vy <= 0.01, f"self.gsign*self.vy = {self.gsign*self.vy}"
        
        dt = self.calc_t_until_dy(dy)
        assert dt>=0, f"dt={dt}, dy={dy}"
        self.move_t(dt)

    def calc_floor_y(self, platHeight:float=1):
        return self.y - self.gsign*(self.width + platHeight)/2

    ################################
    ## CHANGE POSITION/TRAJECTORY ##
    ################################

    def set_trajectory(self, vy:float=None, ay:float=None, vx:float=None, y:float=None, width:float=None, isJump:bool=True, isInput:bool=False):
        if vx is None: vx = self.vx
        if vy is None: vy = self.vy
        if ay is None: ay = self.ay
        if y is None: y = self.y
        if width is None: width = self.width
        self.state_changes += [make_PlayerStateChange(self, y, vx, vy, ay, width, isJump, isInput)]
        self.vy = vy
        self.ay = ay
        self.vx = vx
        self.y = y
        self.width = width

    def calcTUntilTV(self):
        if self.ay==0: return None
        gs = self.gsign
        tv = gs * -self.getTerminalVelocity()
        timeUntilTV = (tv-self.vy) / self.ay
        if timeUntilTV < 0: return None
        return timeUntilTV
    
    def getNextSpeedChange(self):
        for t,speed in self.level.speed_changes:
            if t > self.t:
                return t, speed
        return None,None
    
    def getNextGamemodeChange(self):
        for t,gamemode in self.level.gamemode_changes:
            if t > self.t:
                return t, gamemode
        return None,None


    def move_t(self, dt:float):
        # assert dt>=0        
        midTrajChanges = []
        gs = self.gsign

        if self.gamemode != "wave" and gs*self.ay < 0:
            tv = gs * -self.getTerminalVelocity()
            tuTermVel = (tv-self.vy) / self.ay
            if tuTermVel >= 0 and dt > tuTermVel:
                midTrajChanges += [(tuTermVel,"terminal velocity", {"velocity": tv})]

        if self.gamemode=="ship" and gs*self.ay > 0:
            utv = gs * 14.44892935483871
            tuUpTermVel = (utv-self.vy) / self.ay
            if tuUpTermVel >= 0 and dt > tuUpTermVel:
                midTrajChanges += [(tuUpTermVel, "terminal velocity", {"velocity": utv})]

        speedChangeT,speedChangeSpeed = self.getNextSpeedChange()
        if speedChangeT is not None:
            tuSpeedChange = speedChangeT - self.t
            if dt > tuSpeedChange:
                midTrajChanges += [(tuSpeedChange,"speed change", {"speed": speedChangeSpeed})]

        gamemodeChangeT,gamemode = self.getNextGamemodeChange()
        if gamemodeChangeT is not None:
            tuGamemodeChange = gamemodeChangeT - self.t
            if dt > tuGamemodeChange:
                midTrajChanges += [(tuGamemodeChange,"gamemode change", {"gamemode": gamemode})]
                # print(f"midTrajChanges: {midTrajChanges}")


        if midTrajChanges:
            finalT = self.t+dt
            if len(midTrajChanges) > 1:
                midTrajChanges = sorted(midTrajChanges, key=lambda x:x[0])
            prevCdt = None
            for cdt, ctype, props in midTrajChanges:
                final_cdt = cdt
                if prevCdt is not None: final_cdt -= prevCdt
                self.move_kinematic(final_cdt)
                prevCdt = cdt
                
                if ctype=="speed change":
                    speed = props["speed"]
                    newvy = self.gsign*self.vx * [-1,1][self.isHolding] if self.gamemode=="wave" else self.vy
                    self.set_trajectory(vx = vals.getSpeedBPS(speed), vy=newvy, isJump=False,isInput=False)
                    self.level.add_speed_change(self.x, self.y, self.width, speed)
                
                elif ctype=="gamemode change":
                    # print("gamemode change")
                    gamemode = props["gamemode"]
                    self.gamemode = gamemode
                    self.width = self.getWidth()
                    if not self.isOnPlatform: 
                        if self.gamemode=="wave":
                            self.isOnPlatform = False
                            newvy = self.gsign*self.vx * [-1,1][self.isHolding]
                            self.set_trajectory(ay=0, vy=newvy, isJump=False,isInput=False)
                        else:
                            self.set_trajectory(ay = np.sign(self.ay) * self.getG(), isJump=False,isInput=False)
                    self.level.add_gamemode_change(self.x, self.y, self.width, gamemode)
                
                elif ctype=="terminal velocity":
                    self.set_trajectory(vy=props["velocity"], ay=0, isJump=False, isInput=False)
            self.move_kinematic(finalT-self.t)
        else:
            self.move_kinematic(dt)
        

    def move_kinematic(self, dt):
        self.t += dt
        self.x += dt*self.vx
        self.y = self.y + self.vy*dt + 0.5*self.ay*dt**2
        self.vy += self.ay*dt

        
    def move_x(self, dx:float):
        dt = dx/self.vx
        self.move_t(dt)

    def flipGravity(self):
        self.gsign *= -1

    def setTraj_jump(self, new_vy:float, flipGravity:bool = False):
        if flipGravity: self.gsign *= -1
        self.set_trajectory(vy = new_vy, ay = self.getGWithSign())
    
    def setTraj_wave(self, direction:int, isInput:bool):
        assert self.gamemode=="wave" and direction in {-1,1}
        if self.isMini: new_angle = self.gsign*60
        else: new_angle = self.gsign*45
        self.setTraj_lineAngle(direction * new_angle, isInput)

    def setTraj_fall(self):
        self.isOnPlatform = False
        if self.gamemode=="wave":
            self.setTraj_wave(-1, False)
        else:
            self.set_trajectory(ay = self.getGWithSign(), isJump=False,isInput=False)
    
    def setTraj_hitPlatform(self):
        self.set_trajectory(vy=0, ay=0, isJump=False,isInput=False)

    def setTraj_line(self, vy:float, isInput:bool):
        self.set_trajectory(vy=vy, ay=0, isJump=isInput,isInput=False)
    
    def setTraj_lineAngle(self, angle_deg:float, isInput:bool):
        # self.setTraj_line(self.vx * math.tan(angle_deg * np.pi/180))
        self.set_trajectory(vy=self.vx * math.tan(angle_deg * np.pi/180), ay=0, isJump=isInput,isInput=isInput)

    def spider_teleport(self, dy, isClick:bool):
        self.isOnPlatform = True
        new_y = 0.5+int(self.y + dy)
        self.spider_teleports += [(float(self.x), float(self.y), float(new_y), float(self.width))]
        self.set_trajectory(y=new_y, vy=0, ay=0, isInput=isClick, isJump=True)
        self.flipGravity()
        # self.setTraj_line(0, False)

    def setTraj_normalClick(self):
        if self.gamemode=="cube":
            # self.setTraj_jump(self.gsign*self.getJumpYV())
            self.set_trajectory(vy = self.gsign*self.getJumpYV(), 
                                ay = self.getGWithSign(),
                                isInput=True)
        elif self.gamemode=="ship":
            self.set_trajectory(ay = -self.getGWithSign(),
                                isInput=True)
        elif self.gamemode=="ball":
            # self.setTraj_jump(new_vy = self.gsign*self.getJumpYV(), flipGravity=True)
            self.flipGravity()
            self.set_trajectory(vy = -self.gsign*self.getJumpYV(),
                                ay = self.getGWithSign(),
                                isInput=True)
        elif self.gamemode=="ufo":
            # self.setTraj_jump(new_vy = self.gsign*self.getJumpYV())
            self.set_trajectory(vy = self.gsign*self.getJumpYV(),
                                ay = self.getGWithSign(),
                                isInput=True)
    
    def setTraj_release(self):
        if self.gamemode=="ship":
            self.set_trajectory(ay = self.gsign*-self.getG(),
                                isInput=True)
        # elif self.gamemode=="wave":

    def getExactOrbYV(self, orbtype:str):
        flipGravity = orbtype in {"blue","green"}
        orbYV = vals.getOrbYV(self.isMini,self.gamemode,self.speed,orbtype)
        if orbtype in {"green","black"}: 
            orbYV *= -1
        return self.gsign*orbYV, flipGravity

    def setTraj_clickOrb(self, orbtype:str):
        orbYV = vals.getOrbYV(self.isMini,self.gamemode,self.speed,orbtype)
        if orbtype in {"blue","black"}: orbYV *= -1
        if orbtype in {"blue","green"}: self.flipGravity()
        # self.setTraj_jump(self.gsign * orbYV, flipGravity=flipGravity)
        self.set_trajectory(vy=self.gsign*orbYV,
                            ay=self.getGWithSign(),
                            isInput=True)

    def setTraj_hitPad(self, padtype:str):
        padYV = vals.getPadYV(self.isMini, self.gamemode, padtype)
        # self.setTraj_jump(self.gsign * padYV, flipGravity=flipGravity)
        if padtype=="blue": 
            self.gsign *= -1
            padYV *= -1
        self.set_trajectory(vy=self.gsign*padYV,
                            ay=self.getGWithSign())



    def setTraj_hitGravityPortal(self):
        self.gsign *= -1
        # gpvy_max = 13.908837889218905
        # if self.gsign*self.vy > gpvy_max:
            # self.set_trajectory(new_ay = self.getGWithSign(), new_vy=self.gsign*gpvy_max)
        if self.gamemode=="wave":
            self.setTraj_wave(self.gsign * [-1,1][self.isHolding], False)
        else:
            self.set_trajectory(vy=self.vy/2, ay=self.getGWithSign(), isJump=False)

    # def setTraj_hitGravityPortal(self):
    #     self.flipGravity()
        

    ########################
    ### calc information ###
    ########################

    def getLastJumpTC(self):
        for sc in self.state_changes[::-1]:
            if sc.isJump: return sc

    def getLastNthJumpTC(self,n):
        # return self.state_changes[-1].y
        for sc in self.state_changes[::-1]:
            if sc.isJump: 
                n -= 1
                if n == 0:
                    return sc

    def getLastJumpY(self):
        # return self.state_changes[-1].y
        for sc in self.state_changes[::-1]:
            if sc.isJump: return sc.y

    def getLastNthJumpY(self,n):
        # return self.state_changes[-1].y
        for sc in self.state_changes[::-1]:
            if sc.isJump: 
                n -= 1
                if n == 0:
                    return sc.y
    
    def calcYAtX(self, x:float):
        assert x>=0
        mrsc = self.state_changes[0]
        for sc in self.state_changes[1:]:
            if sc.x >= x: break
            mrsc = sc

        dt = (x-mrsc.x) / mrsc.vx
        return calc_y_after_t(mrsc.y, mrsc.vy, mrsc.ay, dt)
    
    def calcXYAtT(self, t:float):
        assert t>=0
        mrsc = self.state_changes[0]
        for sc in self.state_changes[1:]:
            if sc.t > t: break
            mrsc = sc
        dt = t-mrsc.t
        return mrsc.x + mrsc.vx*dt, calc_y_after_t(mrsc.y, mrsc.vy, mrsc.ay, dt)
    
    # def shallowCopyAtT(self, t:float):
    #     assert t>=0
    #     mrsc = self.state_changes[0]
    #     for sc in self.state_changes[1:]:
    #         if sc.t > t: break
    #         mrsc = sc
    #     dt = t-mrsc.t
    #     x = mrsc.x + mrsc.vx*dt
    #     y = calc_y_after_t(mrsc.y, mrsc.vy, mrsc.ay, dt)
    #     vy = mrsc.vy + mrsc.ay*dt

    #     # return PlayerSnapshot(t,x,y,mrsc.vx,vy,mrsc.ay)
    #     player_copy = copy.copy(self)

    def setTrajFromStateChange(self, psc):
        # self.t = psc.player.t
        # self.x = psc.player.x
        self.y = psc.player.y
        self.vx = psc.player.vx
        self.vy = psc.player.vy
        self.ay = psc.player.ay
        self.width = psc.player.width
    
    def hitboxInPrevPath(self, hitbox):
        return self.hitboxInPath(hitbox, True)

    def hitboxInPath(self, hitbox, leftOnly:bool=False):
        hx,hy,hw,hh = hitbox
        minCollisionX = hx - hw/2 - self.width/2
        maxCollisionX = hx + hw/2 + self.width/2
        if minCollisionX<0: return False
        step = 0.2
        if leftOnly: xs = [*np.arange(minCollisionX, self.x, step)] + [self.x]
        else: xs = [*np.arange(minCollisionX, maxCollisionX, step)]
        for x in xs:
            py = self.calcYAtX(x)
            if aabb( (x,py,self.width,self.width), hitbox):
                return True
        
        for x,y1,y2,w in self.spider_teleports:
            dy = abs(y2-y1)
            miny = min(y1,y2)
            if aabb((x,miny,w,dy),hitbox):
                return True

        return False
    
    def hitboxTooCloseToPath(self, hitbox, leftOnly:bool=False):
        hx,hy,hw,hh = hitbox
        minCollisionX = hx - hw/2 - self.width/2
        maxCollisionX = hx + hw/2 + self.width/2
        if minCollisionX<0: return False

        step = 0.2
        min_dist = 1

        if leftOnly: xs = [*np.arange(minCollisionX, self.x, step)] + [self.x]
        else: xs = [*np.arange(minCollisionX, maxCollisionX, step)]

        for x in xs:
            py = self.calcYAtX(x)
            plhitbox = (x,py,self.width,self.width)
            trd = twoRectDist( plhitbox, hitbox)
            # print(f"twoRectDist({plhitbox},{hitbox}) = {trd}")
            if trd < min_dist:
                return True
        
        for x,y1,y2,w in self.spider_teleports:
            dy = abs(y2-y1)
            miny = min(y1,y2)
            plhitbox = (x,miny,w,dy)
            trd = twoRectDist(plhitbox,hitbox)
            # print(f"twoRectDist({plhitbox},{hitbox}) = {trd}")
            if trd < min_dist:
                return True

        return False

def aabb(hitbox1, hitbox2):
    x1,y1,w1,h1 = hitbox1
    x2,y2,w2,h2 = hitbox2
    return abs(x1-x2) <= (w1+w2)/2 and abs(y1-y2) <= (h1+h2)/2
    
def twoRectDist(hitbox1, hitbox2):
    x1, y1, w1, h1 = hitbox1
    x2, y2, w2, h2 = hitbox2

    dx = abs(x1 - x2) - (w1 + w2) / 2
    dy = abs(y1 - y2) - (h1 + h2) / 2
    dx = max(dx, 0)
    dy = max(dy, 0)

    return math.hypot(dx, dy)

"""
@dataclass
class PlayerStateChange:
    player:GDPlayerEstimate

    dy:float
    dvx:float
    dvy:float
    day:float

    isJump:bool
    isInput:bool"""

class PlayerStateChange:
    def __init__(self, 
        player:GDPlayerEstimate,
        dy:float,
        dvx:float,
        dvy:float,
        day:float,
        isJump:bool,
        isInput:bool):

        self.player=player
        self.dy=dy
        self.dvx=dvx
        self.dvy=dvy
        self.day=day
        self.isJump=isJump
        self.isInput=isInput

    @property
    def t(self): return self.player.t
    @property
    def x(self): return self.player.x
    @property
    def y(self): return self.player.y
    @property
    def vx(self): return self.player.vx
    @property
    def vy(self): return self.player.vy
    @property
    def ay(self): return self.player.ay
    @property
    def width(self): return self.player.width   
    
    def __str__(self):
        return "PlayerStateChange(" + ", ".join([
            f"t={self.t}",
            f"x={self.x}",
            f"y={self.y}",
            f"vx={self.vx}",
            f"vy={self.vy}",
            f"ay={self.ay}",
            f"width={self.width}",
            f"dy={self.dy}",
            f"dvx={self.dvx}",
            f"dvy={self.dvy}",
            f"day={self.day}",
            f"isJump={self.isJump}",
            f"isInput={self.isInput}"
        ])+")"



    
def make_PlayerStateChange(old_player:GDPlayerEstimate, new_y:float, new_vx:float, new_vy:float, new_ay:float, width:float, isJump:bool, isInput:bool):
    player_copy = copy.copy(old_player)
    player_copy.state_changes = old_player.state_changes[:]
    player_copy.y = new_y
    player_copy.vx = new_vx
    player_copy.vy = new_vy
    player_copy.ay = new_ay
    player_copy.width = width

    return PlayerStateChange(
        player = player_copy,
        
        dy = new_y - old_player.y,
        dvx = new_vx - old_player.vx,
        dvy = new_vy - old_player.vy,
        day = new_ay - old_player.ay,
        isJump = isJump,
        isInput = isInput,
    )