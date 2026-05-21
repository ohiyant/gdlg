from gen.gdlevel import GDLevel
from .gdplayer_est import GDPlayerEstimate, PlayerStateChange
from . import random_audio_data as ad
from gen import vals
from gen.final_v3 import DATASET_CLASSES
INSTRUMENT_TO_ID = {instr:i for i,instr in enumerate(DATASET_CLASSES)}

import gymnasium as gym,numpy as np,math,random,copy
from dataclasses import dataclass, field
from typing import Callable

from abc import ABC, abstractmethod


@dataclass
class ActionSimple:
    gamemodes:set[str]
    func:Callable
    isPossible:Callable
    name:str = "unnamed action"

@dataclass
class ActionResult:
    willPlaceJumpNext:bool
    notAllowedActions:set[str] = field(default_factory=set)
    releaseX:float=None
    # placeOptionsTrigger:bool=True

ALL_GAMEMODES = {"cube","ship","ball","ufo","wave","robot","spider","swing"}
BUFFER_GAMEMODES = {"cube","ball","robot","spider"}
GAMEMODE_TO_ID = {gamemode:i for i,gamemode in enumerate(["cube","ship","ball","ufo","wave","robot","spider","swing"])}
ALL_GAMEMODES_BUT_WAVE = ALL_GAMEMODES - {"wave"}





class LevelGenEnv(gym.Env):

    def __init__(self, start_level:GDLevel=None, sound_events_df=None):
        super().__init__()
        
        if sound_events_df is None and start_level is None:
            self.IS_TRAINING = True
        else:
            self.soundEventsDf = sound_events_df
            self.IS_TRAINING = False
            # self.ONSETS = [sed["timestamp"] for sed in sound_event_dicts]
            self.ONSETS = [*sound_events_df["timestamp"]]
            self.start_level = start_level
            # assert inputs is None or sorted(sum(map(list,inputs),[])) == sum(map(list,inputs),[])
            # assert inputs is None or sorted(inputs) == inputs

        self.reset()

        click_actions, between_actions = get_actions(self)
        self.actions = click_actions + between_actions
        
        self.action_lookup = {(gamemode,ipc):[] for gamemode in ALL_GAMEMODES for ipc in [False,True]} # { (gamemode, isPlacingClick) : [(action index, Action), ...] }
        for i,action in enumerate(click_actions):
            for gamemode in action.gamemodes:
                self.action_lookup[(gamemode, True)] += [(i,action)]
        for i,action in enumerate(between_actions):
            i += len(click_actions)
            for gamemode in action.gamemodes:
                self.action_lookup[(gamemode, False)] += [(i,action)]

        self.action_space = gym.spaces.Discrete(len(self.actions))
        self.observation_space = gym.spaces.Box(-np.inf, np.inf, (6,))
        

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)

        self.isPlacingJump = False
        self.isPlacingBuffer = False
        # self.terminated = False
        self.last2ClickTime = -10*TRIPLE_CLICK_TIME_LIMIT
        self.lastClickTime = -2*DOUBLE_CLICK_TIME_LIMIT
        self.chosen_actions = []
        self.soundEventCounter = 0
        if self.IS_TRAINING:
            duration = random.uniform(10,30)
            change_ts = [*np.linspace(0,duration,5)][:-1]
            self.level = GDLevel(
                gamemode_changes = [(t, random.choice(vals.GAMEMODES)) for t in change_ts],
                speed_changes = [(t, random.choice(vals.SPEEDS)) for t in change_ts],
                start_y = 300,
            )
            # self.jumpTsLeft = ad.make_random_separated_clicks(random.uniform(10,50))[::-1]
            # self.onsetsLeft = ad.make_random_separated_clicks(random.uniform(10,50))
            self.soundEventsDf = ad.generate_random_seds(duration)
            # self.onsetsLeft = [sed["timestamp"] for sed in self.soundEventDicts]
            self.onsetsLeft = [*self.soundEventsDf["timestamp"]]
        else:
            
            # self.jumpTsLeft = self.INPUTS[::-1]
            self.onsetsLeft = [*self.ONSETS]

            self.level = self.start_level
        self.player = GDPlayerEstimate(self.level)

        self.not_allowed_actions = set()
        
        info = {}
        observation = self.get_observation()
        
        return observation,info
    

    def action_masks(self):
        logIP = False
        mask = np.zeros(self.action_space.n, dtype=bool)
        dtNext = self.calcTimeUntilNextClick()
        possibleActions = self.action_lookup[(self.player.gamemode, self.isPlacingJump)]

        self.isPlacingBuffer = False
        dtLastClick = self.player.t - self.lastClickTime
        dtLast2Click = self.player.t - self.last2ClickTime
        dtLastJump = 10 if self.soundEventCounter-2 < 0 else self.player.t - self.onsetsLeft[self.soundEventCounter-2]
        isFast = dtLastClick <= DOUBLE_CLICK_TIME_LIMIT or dtLastJump + dtNext <= 2*TRIPLE_CLICK_TIME_LIMIT
        onlyPlacePad = dtLastClick <= DOUBLE_CLICK_TIME_LIMIT or dtLast2Click <= 2*TRIPLE_CLICK_TIME_LIMIT
        if self.player.gamemode in BUFFER_GAMEMODES and isFast and abs(self.player.vy) > 15: 
            self.isPlacingBuffer = True
        if logIP: print(f"dtLastClick={dtLastClick}, dtLast2Click={dtLast2Click}, dtLastJump = {dtLastJump} jtc={self.soundEventCounter} isFast={isFast}, onlyPlacePad={onlyPlacePad}")
        
        PAD_ACTIONS = {ActionYellowPad.__name__, ActionBluePad.__name__, ActionPinkPad.__name__, ActionRedPad.__name__}
        # FAST_ACTIONS = {acc.__name__ for acc in [ActionBlueOrb, ActionBlackOrb, ActionCubeClick, ActionShipClick, ActionSpiderClick]} | PAD_ACTIONS
        FAST_ORBS = {acc.__name__ for acc in [ActionBlueOrb, ActionBlackOrb]}

        # DISABLED_ACTION_NAMES = {ActionPinkPad.__name__, ActionWaveHold.__name__, ActionWaveRelease.__name__}
        DISABLED_ACTION_NAMES = {ActionPinkPad.__name__}#, ActionWaveClick.__name__}

        for i,action in possibleActions:
            aname = action.__class__.__name__
            if aname in self.not_allowed_actions:
                mask[i] = False
                if logIP: print(f"{aname} is not allowed")
            
            elif not self.isPlacingJump and aname == ActionCubeFallAndBlock.__name__:
                mask[i] = False
            
            elif self.isPlacingJump and isFast and "Orb" in aname and aname not in FAST_ORBS:
                mask[i] = False
                if logIP: print(f"{aname}: isFast")
            
            elif self.player.gamemode != "wave" and self.isPlacingJump and onlyPlacePad and aname not in PAD_ACTIONS:
                mask[i] = False
                if logIP: print(f"{aname}: onlyPlacePad")

            elif aname == ActionSpiderPad.__name__ and self.player.speed=="0.5x":
                mask[i] = False

            # elif aname in {ActionPinkPad.__name__, ActionWaveHold.__name__, ActionWaveRelease.__name__}:
            elif aname in DISABLED_ACTION_NAMES:
                mask[i] = False

            elif self.getLastNthClickActionName(1) == ActionBallClick.__name__ and aname == ActionSpiderPad.__name__:
                mask[i] = False

            else:
                mask[i] = action.isPossible(dtNext)

            if isFast and self.player.gamemode=="wave" and aname == ActionWaveClick.__name__:
                mask[i] = False
                # if logIP: print(f"{aname}: isPossible = {mask[i]}")
            

        
        if self.isPlacingJump and not self.player.isOnPlatform and self.player.gamemode != "wave":
            n = 2
            ljy = self.player.getLastNthJumpY(n)
            if ljy is not None:
                dyn = self.player.gsign * (self.player.y - ljy)
                if abs(dyn) >= 3:
                    for i,action in possibleActions:
                        # if action.DIRECTION is None: print(action.__class__.__name__)
                        if dyn>0 and action.DIRECTION > 0:
                            # disable up actions
                            if logIP: print(f"{action.__class__.__name__} disabled b/c up action")
                            mask[i] = False
                        if dyn<0 and action.DIRECTION < 0:
                            # disable down actions
                            if logIP: print(f"{action.__class__.__name__} disabled b/c down action")
                            mask[i] = False

        if not any(mask): # NO ACTIONS ARE POSSIBLE
            for i,action in enumerate(self.actions):
                if action.__class__.__name__ == ActionPlaceNothing.__name__:
                    mask[i] = True 
            
            # self.terminated = True
            # print(f"\ngamemode {self.player.gamemode}\nisOnPlatform={self.player.isOnPlatform}\ntimeUntilNextClick={self.calcTimeUntilNextClick()}\n" + ",\n".join(action.__class__.__name__ for i,action in self.action_lookup[(self.player.gamemode, self.isPlacingJump)]) + " are not possible")
        return mask


    def step(self,action):
        # truncated = len(self.jumpTsLeft)==0
        truncated = self.soundEventCounter >= len(self.onsetsLeft)
        # if not self.terminated:

        chosen_action = self.actions[action]
        self.chosen_actions += [chosen_action]
        
        clickX = self.player.x
        if chosen_action.isInput:
            self.level.add_object_from_level(2899, clickX, self.level.start_y-20, "155,2,36,1,165,-1,20,2")
            self.last2ClickTime = self.lastClickTime
            self.lastClickTime = self.player.t

        action_result = chosen_action.execute()

        if chosen_action.isInput:
            releaseX = rx if (rx:=action_result.releaseX) else clickX+0.2
            if len(self.chosen_actions)>=2 and self.chosen_actions[-2].__class__.__name__ == "ActionCubeFallAndBlock": 
                releaseX += 0.5
            self.level.add_object_from_level(2899, releaseX, self.level.start_y-20, "155,2,36,1,165,1,20,2")
            
        # if action_result.willPlaceJumpNext and len(self.jumpTsLeft)>0:
            # self.jumpTsLeft.pop()
        if action_result.willPlaceJumpNext and self.soundEventCounter < len(self.onsetsLeft):
        # if chosen_action.__class__.__name__ in CLICK_ACTION_NAMES and self.soundEventCounter < len(self.onsetsLeft):
            self.soundEventCounter += 1
        self.isPlacingJump = action_result.willPlaceJumpNext

        self.not_allowed_actions = action_result.notAllowedActions

        
        info = {}
        observation = self.get_observation()
        reward = self.calc_rwd()
        terminated = False
        return observation,reward,terminated,truncated,info
        
    
    ############
    ## helper ##
    ############

    def get_observation(self):
        lastActionName = self.getLastNthClickActionName(1)
        if lastActionName is None: lastActionDiscr=-1
        else: lastActionDiscr = ACTION_NAME_INDS[lastActionName]
        gamemode_id = GAMEMODE_TO_ID[self.player.gamemode]

        if self.soundEventCounter >= len(self.soundEventsDf):
            return np.array([self.player.gsign, gamemode_id, lastActionDiscr, 0,0,0])
        # sed = self.soundEventDicts[self.soundEventCounter]
        sed = self.soundEventsDf.iloc[self.soundEventCounter]
        instrument_id = INSTRUMENT_TO_ID[sed["instrument"]]
        intensity = sed["intensity"]
        pitch = sed["pitch_hz"]
        if self.soundEventCounter>0:
            # prev_pitch = self.soundEventDicts[self.soundEventCounter-1]["pitch_hz"]
            prev_pitch = self.soundEventsDf.iloc[self.soundEventCounter-1]["pitch_hz"]
            dpitch = pitch - prev_pitch
        else: dpitch = 0
        
        return np.array([
            self.player.gsign,
            gamemode_id,
            lastActionDiscr,
            instrument_id,
            intensity,
            dpitch,
        ])

    def calc_rwd(self):
        lastAction = self.chosen_actions[-1]
        sc = self.player.getLastNthJumpTC(1)
        prev_sc = self.player.getLastNthJumpTC(2)

        if self.soundEventCounter >= len(self.soundEventsDf):
            sound_dict = self.soundEventsDf.iloc[self.soundEventCounter-1]  
        else: sound_dict = self.soundEventsDf.iloc[self.soundEventCounter]
        
        prev_sound_dict = self.soundEventsDf.iloc[self.soundEventCounter-1]

        rwd = self.score_action(sc, prev_sc, sound_dict, prev_sound_dict, lastAction)
        return rwd
    
    def score_action(self, sc:PlayerStateChange, prev_sc:PlayerStateChange, sound_dict, prev_sound_dict, action):
        rwd = 0
        instrument_score = 0
        intensity_score = 0
        pitch_score = 0

        action_name = action.__class__.__name__
        if action_name in BETWEEN_ACTION_NAMES:
            if action_name == ActionFallAndPlatformUntilNextClick.__name__:
                rwd += 10
            return 0
        elif action_name in {
            ActionCubeClick.__name__,
            ActionShipClick.__name__,
            ActionBallClick.__name__,
            ActionRobotClick.__name__,
            ActionSpiderClick.__name__,
        }:
            rwd += 5
        
        instrument = sound_dict["instrument"]
        intensity = sound_dict["intensity"]
        dpitch = sound_dict["pitch_hz"] - prev_sound_dict["pitch_hz"]
        dy = 0 if prev_sc is None else sc.y - prev_sc.y
        # lastActionName = self.getLastNthClickActionName(1)
        
        instrument_score = 10 if action_name in INSTRUMENT_PREFERRED_ACTIONS[instrument] else 0
        k = 0.01
        intensity_score -= k * (abs(sc.dvy) - intensity) ** 2
        intensity_score -= k * (abs(sc.vy) - 2*intensity) ** 2
        pitch_score = 10 if dy*dpitch>0 else 0


        rwd += instrument_score + intensity_score + pitch_score
        return rwd

    
    def getLastNthClickActionName(self,n):
        chosen_actions = self.chosen_actions
        for action in chosen_actions[::-1]:
            if action.__class__.__name__ in CLICK_ACTION_NAMES:
                n -= 1
                if n==0:
                    return action.__class__.__name__
        return None

    

    def calcTimeUntilNextClick(self):
        """returns the difference between the next click time and the player's `t` value"""
        # if self.jumpTsLeft:
        #     return self.jumpTsLeft[-1] - self.player.t
        if self.soundEventCounter < len(self.onsetsLeft):
            return self.onsetsLeft[self.soundEventCounter] - self.player.t
        return 0.2

    def movePlayerFromPositiveJump(self):
        """
        meant for moving the player right after an upwards jump

        moves the player until its gsign * vy <= 0 or until next click with kinematics
        """
        self.player.isOnPlatform = False
        if self.player.gsign * self.player.vy <= 0:
            return ActionResult(willPlaceJumpNext=False)

        min_dt = max(0,-self.player.vy/self.player.ay)
        timeUntilNextClick = self.calcTimeUntilNextClick()
        if timeUntilNextClick is None: timeUntilNextClick = min_dt + 1

        if min_dt < timeUntilNextClick: # player falls before next click
            self.player.move_t(min_dt)
            return ActionResult(willPlaceJumpNext=False)
        else:
            self.player.move_t(timeUntilNextClick)
            return ActionResult(willPlaceJumpNext=True)

    def place_floor(self,x1:float,x2:float):
        floor_y = self.player.calc_floor_y()
        self.level.add_block(x1,floor_y)
        self.level.add_block(x2,floor_y)
        rand_struct = random.randint(0,1)
        if rand_struct==0:
            for x in [x1,x2]: # pillars
                # for y in np.arange(0.5, self.player.y-1, 1):
                #     self.level.add_block(x,y)
                self.level.place_pillar(x, floor_y, self.player.gsign)
        elif rand_struct==1:
            self.level.place_pillar((x1+x2)/2, floor_y, self.player.gsign)
    
        x1 = math.ceil(x1+0.5)-0.5
        x2 = math.floor(x2-0.5)+0.5
        for x in np.arange(x1,x2+1,1): # platform
            self.level.add_block(x,floor_y)

    def floorUntilNextClick(self):
        tunc = self.calcTimeUntilNextClick()
        x1 = self.player.x
        self.player.move_t(tunc)
        x2 = self.player.x
        self.place_floor(x1,x2)
        self.player.isOnPlatform = True




















FALL_LIMIT = 6
FALL_LIMIT_SHIP = 10

DOUBLE_CLICK_TIME_LIMIT = 0.05
TRIPLE_CLICK_TIME_LIMIT = 0.2


def get_actions(genv):
    
    click_actions = [
        ActionYellowOrb(genv),
        ActionBlueOrb(genv),
        ActionPinkOrb(genv),
        ActionBlackOrb(genv),
        ActionRedOrb(genv),
        ActionGreenOrb(genv),
        ActionGreenDashOrbStraight(genv),
        ActionPinkDashOrbStraight(genv),
        ActionSpiderOrbUp(genv),

        ActionYellowPad(genv),
        ActionBluePad(genv),
        ActionPinkPad(genv),
        ActionRedPad(genv),
        ActionSpiderPad(genv),
        
        ActionCubeClick(genv),
        ActionShipClick(genv),
        ActionBallClick(genv),
        ActionUfoClick(genv),
        ActionWaveClick(genv),
        ActionWaveHold(genv),
        ActionWaveRelease(genv),
        ActionRobotClick(genv),
        ActionSpiderClick(genv),
        ActionSpiderClickYellowPad(genv),
        ActionSpiderClickPinkPad(genv),
        ActionSpiderClickBluePad(genv),
        ActionSpiderClickRedPad(genv),
        ActionSwingClick(genv),
    ]

    between_actions = [
        ActionFallAndPlatformUntilNextClick(genv),
        ActionPlaceNothing(genv),
        ActionFallAndGravityPortal(genv),
        ActionCubeFallAndBlock(genv),
        ActionWaveFallAndGravityPortal(genv),
    ]

    for action in click_actions: action.action_type = "click"
    for action in between_actions: action.action_type = "between"
    
    return click_actions, between_actions


ALL_GAMEMODES = {"cube","ship","ball","ufo","wave","robot","spider","swing"}
ALL_GAMEMODES_BUT_WAVE = ALL_GAMEMODES - {"wave"}


class Action(ABC):
    DIRECTION = None
    def __init__(self, genv:LevelGenEnv, gamemodes:set[str], isInput:bool):
        self.genv = genv
        self.gamemodes = gamemodes
        self.direction = None
        self.isInput = isInput

    @property
    def player(self) -> GDPlayerEstimate: 
        return self.genv.player
    
    @property
    def level(self) -> GDLevel:
        return self.genv.level
    # @property
    # def chosen_actions(self) -> list: return self.genv.getChosenActions()

    @abstractmethod
    def isPossible(self, dt:float) -> bool: pass
    @abstractmethod
    def execute(self) -> ActionResult: pass

    # def place_spikes_after_action(self):
    #     lastTC = self.player.getLastJumpTC()
    #     dt = self.player.t - lastTC.t
    #     snap = self.player.calcSnapshotAtT(self.player.t - dt/2)
    #     # pw = self.player.width
    #     theta = math.atan(snap.vy/snap.vx)
    #     dist = 1.5
    #     dx = dist * math.sin(theta)
    #     dy = dist * math.cos(theta)
    #     if dy<0: rot1,rot2 = 0,180
    #     else: rot1,rot2 = 180,0
    #     self.level.add_spike(snap.x-dx, snap.y+dy, rotation=rot1)
    #     self.level.add_spike(snap.x+dx, snap.y-dy, rotation=rot2)

        
        
def place_spikes_around_player(level:GDLevel, player:GDPlayerEstimate):
    theta = math.atan(player.vy/player.vx)
    dist = 1.5
    dx = dist * math.sin(theta)
    dy = dist * math.cos(theta)
    level.add_spike(player.x-dx, player.y+dy)
    level.add_spike(player.x+dx, player.y-dy)


def aabb(hitbox1, hitbox2):
    x1,y1,w1,h1 = hitbox1
    x2,y2,w2,h2 = hitbox2
    return abs(x1-x2) <= (w1+w2)/2 and abs(y1-y2) <= (h1+h2)/2




########################
## ACTIONS FOR CLICKS ##
########################


class ActionOrb(Action):
    def __init__(self, genv:LevelGenEnv, orbtype:str, nextNotAllowedActions:set=None, notAllowedGamemodes:set=None):
        if notAllowedGamemodes is None: notAllowedGamemodes = set()
        super().__init__(genv, ALL_GAMEMODES_BUT_WAVE-{"ship"}-notAllowedGamemodes, True)
        self.orbtype = orbtype
        self.nnaa = set() if nextNotAllowedActions is None else nextNotAllowedActions

    def isPossible(self, dt:float):
        newYV, flipGravity = self.player.getExactOrbYV(self.orbtype)
        dvy = abs(self.player.vy - newYV)
        if not flipGravity and dvy < 5: return False
        if self.genv.getLastNthClickActionName(1) == ActionBlackOrb.__name__ \
            and self.genv.chosen_actions[-1] != ActionPlaceNothing.__name__:
            # print(f"not possible b/c {self.genv.getLastNthClickActionName(1)}")
            return False
        if self.player.vx * (self.player.t-self.genv.lastClickTime) < 1: 
            # print(f"{self.player.vx} * ({self.player.t}-{self.genv.lastClickTime}) < 1")
            return False
        return not self.player.isOnPlatform
    
    def execute(self):
        if self.genv.isPlacingBuffer:
            vs = self.player.gsign * self.player.vy
            ow,oh = vals.getOrbHitbox(self.orbtype)
            pw = self.player.width
            px,py = self.player.x, self.player.y
            if vs>0 and self.DIRECTION<0:
                oy = py + self.player.gsign*(pw/2+oh/2)
            elif vs<0 and self.DIRECTION>0:
                oy = py - self.player.gsign*(pw/2+oh/2)
            else: oy = py
            ox = px
            self.level.add_orb(ox,oy,self.orbtype)

        else: self.level.add_orb(self.player.x, self.player.y, self.orbtype)
        
        self.player.setTraj_clickOrb(self.orbtype)
        ar = self.genv.movePlayerFromPositiveJump()
        ar.notAllowedActions = self.nnaa
        return ar

class ActionYellowOrb(ActionOrb):
    DIRECTION = 1
    def __init__(self, genv):
        super().__init__(genv, "yellow", notAllowedGamemodes={"ufo"})

class ActionBlueOrb(ActionOrb):
    DIRECTION = 1
    def __init__(self, genv):
        super().__init__(genv, "blue")

class ActionPinkOrb(ActionOrb):
    DIRECTION = 1
    def __init__(self, genv):
        super().__init__(genv, "pink")
        
class ActionGreenOrb(ActionOrb):
    DIRECTION = -1
    def __init__(self, genv):
        super().__init__(genv, "green", nextNotAllowedActions={ActionBlueOrb.__name__})
    
class ActionBlackOrb(ActionOrb):
    DIRECTION = -1
    def __init__(self, genv:LevelGenEnv):
        super().__init__(genv, "black")

    def isPossible(self, dt:float):
        if not super().isPossible(dt): return False
        return self.player.gsign*self.player.vy > 0
    
class ActionRedOrb(ActionOrb):
    DIRECTION = 1
    def __init__(self, genv:LevelGenEnv):
        super().__init__(genv, "red", nextNotAllowedActions={self.__class__.__name__})

    # def isPossible(self, dt:float):
    #     return not self.player.isOnPlatform



class ActionDashOrb(Action):
    def __init__(self, genv:LevelGenEnv, color:str, angle:float):
        assert color in {"green", "pink"}

        super().__init__(genv, ALL_GAMEMODES-{"ship","wave"}, True)
        self.angle = angle
        self.color = color
        self.flipGravity = color=="pink"
        self.DIRECTION = angle

    def isPossible(self, dt:float):
        if dt < 0.5: return False
        if self.player.vx * (self.player.t-self.genv.lastClickTime) < 1: return False
        return not self.player.isOnPlatform
    
    def execute(self):
        tunc = self.genv.calcTimeUntilNextClick()
        hold_time = tunc/2
        self.level.add_orb(self.player.x, self.player.y, f"{self.color}_dash")
        
        # self.player.set_trajectory(new_vy = self.player.vx * math.sin(self.angle), new_ay=0)
        if self.flipGravity: self.player.flipGravity()
        # self.player.setTraj_line(self.player.vx * math.sin(self.angle))
        self.player.setTraj_lineAngle(self.angle, True)
        self.player.move_t(hold_time)
        if self.player.gamemode == "wave":
            self.player.set_trajectory(vy=-self.player.gsign*self.player.vx, ay=0, isInput=True)
        else: self.player.set_trajectory(vy=0, ay=self.player.getGWithSign(), isInput=True)
        return ActionResult(willPlaceJumpNext=False, releaseX=self.player.x)

class ActionGreenDashOrbStraight(ActionDashOrb):
    # DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, "green", 0)

class ActionPinkDashOrbStraight(ActionDashOrb):
    def __init__(self, genv):
        super().__init__(genv, "pink", 0)
    

def spiderRandomTeleportPlatformUntilNextClick(action:Action, isClick:bool):
    round_diff = action.player.y-int(action.player.y)+0.5
    dy_int = random.randint(2,4)
    dy = action.player.gsign*dy_int# - round_diff
    action.player.spider_teleport(dy,isClick=isClick)
    action.genv.floorUntilNextClick()
    return ActionResult(willPlaceJumpNext=True)



class ActionSpiderOrbUp(Action):
    DIRECTION = 1
    def __init__(self, genv):
        super().__init__(genv, ALL_GAMEMODES_BUT_WAVE, True)

    def isPossible(self, dt):
        if self.genv.getLastNthClickActionName(1) == ActionBlackOrb.__name__: return False
        if self.player.vx * (self.player.t-self.genv.lastClickTime) < 1: return False
        return not self.player.isOnPlatform
    
    def execute(self):
        self.level.add_orb(self.player.x, self.player.y, "spider", direction=self.player.gsign)
        return spiderRandomTeleportPlatformUntilNextClick(self,True)


class ActionPad(Action):
    DIRECTION = 1
    def __init__(self, genv:LevelGenEnv, padtype:str):
        super().__init__(genv, ALL_GAMEMODES-{"ship","wave"}, False)
        self.padtype = padtype
    
    def isPossible(self, dt):
        # l1an = self.genv.getLastNthClickActionName(1)
        # l2an = self.genv.getLastNthClickActionName(2)
        # if "Pad" in str(l2an) and "Pad" in str(l1an): return False # no more than 2 pads in a row
        if self.player.isOnPlatform: return False
        if self.player.gsign * self.player.vy > 0: return False # player is not falling
        # padw,padh = vals.getPadHitbox(self.padtype)
        # x,y = self.player.x, self.player.y
        # plh = self.player.width
        # if abs(self.player.vy) <= 10:
        #     padx = x + plh/2 + padw/2
        #     pady = y - self.player.gsign*(plh/2 - padh/2)
        #     # self.level.add_pad(x + plh/2 + padw/2, y - self.player.gsign*(plh/2 - padh/2), self.padtype, direction=self.player.gsign)
        # else:
        #     padx = x
        #     pady = y - self.player.gsign*(plh/2 + padh/2)
        # if hitboxWillBeInPath(self.player, (padx,pady,padw,padh)): return False
        return True

    def execute(self):
        padw,padh = vals.getPadHitbox(self.padtype)
        x,y = self.player.x, self.player.y
        plh = self.player.width
        if abs(self.player.vy) <= 10:
            padx = x + plh/2 + padw/2
            pady = y - self.player.gsign*(plh/2 - padh/2)
            # self.level.add_pad(x + plh/2 + padw/2, y - self.player.gsign*(plh/2 - padh/2), self.padtype, direction=self.player.gsign)
        else:
            padx = x
            pady = y - self.player.gsign*(plh/2 + padh/2)
            # self.level.add_pad(x, y - self.player.gsign*(plh/2 + padh/2), self.padtype, direction=self.player.gsign)
        self.level.add_pad(padx, pady, self.padtype, direction=self.player.gsign)
        self.player.setTraj_hitPad(self.padtype)
        return self.genv.movePlayerFromPositiveJump()
    
class ActionYellowPad(ActionPad):
    def __init__(self, genv):
        super().__init__(genv, "yellow")
        
class ActionBluePad(ActionPad):
    def __init__(self, genv):
        super().__init__(genv, "blue")
        
class ActionPinkPad(ActionPad):
    def __init__(self, genv):
        super().__init__(genv, "pink")
        
class ActionRedPad(ActionPad):
    def __init__(self, genv):
        super().__init__(genv, "red")
    
    def isPossible(self, dt):
        if dt < 0.8: return False
        return super().isPossible(dt)
        
class ActionSpiderPad(ActionPad):
    def __init__(self, genv):
        super().__init__(genv, "spider")
    
    def execute(self):
        padw,padh = vals.getPadHitbox(self.padtype)
        x,y = self.player.x, self.player.y
        plh = self.player.width
        if abs(self.player.vy) <= 10:
            self.level.add_pad(x + plh/2 + padw/2, y - self.player.gsign*(plh/2 - padh/2), self.padtype, direction=self.player.gsign)
        else:
            self.level.add_pad(x, y - self.player.gsign*(plh/2 + padh/2), self.padtype, direction=self.player.gsign)

        return spiderRandomTeleportPlatformUntilNextClick(self,False)

    

class ActionCubeClick(Action):
    DIRECTION = 1
    def __init__(self, genv:LevelGenEnv):
        super().__init__(genv, {"cube"}, True)

    def isPossible(self, dt):
        return self.player.isOnPlatform
    
    def execute(self):
        self.player.setTraj_normalClick()
        # self.level.add_orb(self.player.x, self.player.y, "black")
        return self.genv.movePlayerFromPositiveJump()

class ActionShipClick(Action):
    DIRECTION = 0
    def __init__(self, genv:LevelGenEnv):
        super().__init__(genv, {"ship"}, True)
    
    def isPossible(self, dt:float):
        return True
    
    def execute(self):
        tunc = self.genv.calcTimeUntilNextClick()
        place_spikes_around_player(self.level, self.player)
        self.player.setTraj_normalClick()
        self.player.isOnPlatform = False
        
        gs = self.player.gsign
        max_updy = 3
        min_updy = -3
        max_dt = self.player.calc_t_until_dy(gs * max_updy)
        min_dt = self.player.calc_t_until_dy(gs * min_updy)
        ljy = self.player.getLastNthJumpY(2)
        dy2 = self.player.gsign * (self.player.y - ljy)
        if dy2>0: max_updy=0
        elif dy2<0: min_updy=0
        # print(f"updy=[{min_updy}, {max_updy}]")
        if min_dt is None: min_dt = 0.1
        max_dt = min(max_dt, tunc-0.1)
        min_dt = min(min_dt, tunc-0.1)
        hold_time = random.uniform(min_dt,max_dt)
        self.player.move_t(hold_time)

        self.player.setTraj_release()
        place_spikes_around_player(self.level, self.player)
        
        return ActionResult(willPlaceJumpNext=False, releaseX=self.player.x)
    


class ActionBallClick(Action):
    DIRECTION = 1
    def __init__(self, genv:LevelGenEnv):
        super().__init__(genv, {"ball"}, True)

    def isPossible(self, dt):
        return self.player.isOnPlatform
    
    def execute(self):
        self.player.setTraj_normalClick()
        self.player.isOnPlatform = False
        # return self.genv.movePlayerFromPositiveJumpForBufferGamemodes()
        return ActionResult(False)


class ActionUfoClick(Action):
    DIRECTION = 1
    def __init__(self, genv):
        super().__init__(genv, {"ufo"}, True)

    def isPossible(self, dt):
        return True
    
    def execute(self):
        self.player.setTraj_normalClick()
        self.player.isOnPlatform = False
        return self.genv.movePlayerFromPositiveJump()
    


class ActionWaveClick(Action):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, {"wave"}, True)
    
    def isPossible(self, dt):
        return not self.player.isHolding
    
    def execute(self):
        tunc = self.genv.calcTimeUntilNextClick()
        min_input_time = 0.1
        hold_time = random.uniform(min(min_input_time,tunc/2), max(tunc-min_input_time,tunc/2))
        # print(f"tunc={tunc}, hold_time={hold_time}")
        assert hold_time<tunc
        self.player.setTraj_lineAngle(self.player.gsign*45, True)
        # self.player.setTraj_wave(1)
        self.player.move_t(hold_time)
        # self.player.setTraj
        self.player.setTraj_lineAngle(-self.player.gsign*45, True)
        self.player.isOnPlatform = False
        self.player.isHolding = False
        return ActionResult(willPlaceJumpNext=False, releaseX=self.player.x)


class ActionWaveHold(Action):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, {"wave"}, True)
    
    def isPossible(self, dt):
        return not self.player.isHolding
    
    def execute(self):
        tunc = self.genv.calcTimeUntilNextClick()
        self.player.setTraj_lineAngle(self.player.gsign*45, True)
        self.player.isHolding = True
        self.player.isOnPlatform = False
        self.player.move_t(tunc)
        return ActionResult(willPlaceJumpNext=True, releaseX=self.player.x)
    

class ActionWaveRelease(Action):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, {"wave"}, False)
    
    def isPossible(self, dt):
        return self.player.isHolding
    
    def execute(self):
        releaseX = self.player.x
        tunc = self.genv.calcTimeUntilNextClick()
        self.player.setTraj_lineAngle(-self.player.gsign*45, True)
        self.player.isHolding = False
        self.player.isOnPlatform = False
        self.player.move_t(tunc)
        return ActionResult(willPlaceJumpNext=True, releaseX=releaseX)


class ActionRobotClick(Action):
    DIRECTION = 1
    def __init__(self, genv):
        super().__init__(genv, {"robot"}, True)
    
    def isPossible(self, dt):
        return self.player.isOnPlatform
    
    def execute(self):
        tunc = self.genv.calcTimeUntilNextClick()
        minHoldTime = 0.1
        minReleaseTime = 0.1
        ROBOT_YV = 15
        ROBOT_MAXH = 5
        max_hold = ROBOT_MAXH/ROBOT_YV
        hold_time = random.uniform(
            min(minHoldTime,tunc/2), 
            min(max_hold, max(tunc-minReleaseTime,tunc/2))
        )
        self.player.setTraj_line(self.player.gsign*ROBOT_YV, isInput=True)
        self.player.move_t(hold_time)
        self.player.setTraj_fall()
        return self.genv.movePlayerFromPositiveJump()
    
class ActionSpiderClick(Action):
    DIRECTION = 1
    def __init__(self, genv):
        super().__init__(genv, {"spider"}, True)
    
    def isPossible(self, dt):
        return self.player.isOnPlatform
    
    def execute(self):
        dy = self.player.gsign * random.randint(2,4)
        self.player.spider_teleport(dy, isClick=True)
        self.genv.floorUntilNextClick()
        return ActionResult(True)
    
 
class ActionSpiderClickPad(Action):
    def __init__(self, genv, padtype):
        super().__init__(genv, {"spider"}, True)
        self.padtype = padtype
    
    def isPossible(self, dt):
        return self.player.isOnPlatform
    
    def execute(self):
        dy = self.player.gsign * random.randint(2,4)
        self.player.spider_teleport(dy, isClick=True)
        pw,ph = vals.getPadHitbox(self.padtype)
        self.level.add_block(self.player.x, self.player.y - self.player.gsign*(self.player.width/2 + 1/2))
        self.level.add_pad(self.player.x, self.player.y - self.player.gsign*(self.player.width/2 - ph/2), self.padtype, direction=self.player.gsign)
        self.player.setTraj_hitPad(self.padtype)
        return self.genv.movePlayerFromPositiveJump()

    
class ActionSpiderClickYellowPad(ActionSpiderClickPad):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, "yellow")
        
class ActionSpiderClickPinkPad(ActionSpiderClickPad):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, "pink")
        
class ActionSpiderClickBluePad(ActionSpiderClickPad):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, "blue")
        
class ActionSpiderClickRedPad(ActionSpiderClickPad):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, "red")



class ActionSwingClick(Action):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, {"swing"}, True)
    
    def isPossible(self, dt):
        return True
    
    def execute(self):
        self.player.flipGravity()
        self.player.setTraj_fall()
        return ActionResult(False)


    








##############################
### ACTIONS BETWEEN CLICKS ###
##############################


class ActionFallRandomFromLastJump(Action):
    def __init__(self, genv:LevelGenEnv, gamemodes:set):
        super().__init__(genv, gamemodes, False)
        # self.dyFromPrevYWithSign = self.player.gsign * dyFromPrevY

    def isPossibleForDY(self, dt:float, dyFromPrevY:float):
        dyFromCurY = -self.player.calc_dy_traveled() + dyFromPrevY
        predY = self.player.getLastJumpY()+ dyFromPrevY
        if predY <= self.player.width/2: # PREDICTED Y IS BELOW FLOOR
            # print(f"predY {predY} <= self.player.width/2")
            return False
        if not self.player.will_reach_dy(dt, dyFromCurY): # PLAYER WON'T REACH Y IN TIME
            # print(f"not self.player.will_reach_dy(dt, dyFromCurY)")
            return False
        dtUntilLand = self.player.calc_t_until_dy(dyFromCurY)
        predX = self.player.x + self.player.vx * dtUntilLand

        
        if dt-dtUntilLand < 0.1: 
            # print(f"{dt}-{dtUntilLand} < 0.1")
            return False

        return self.isPossibleForDYExtra(dt, dyFromPrevY, predX, predY, dtUntilLand)
        
    def isPossible(self, dt:float):
        self.possible_dys = []
        # CHOOSE RANGE OF POSSIBLE FALL DISTANCES
        if self.player.gsign * self.player.vy < 0:
            dymin,dymax = -5,0
        else: dymin,dymax = -3,2
        tempy = self.player.y-self.player.calc_dy_traveled()
        round_diff = tempy - int(tempy) + 0.5
        for dy in range(dymin, dymax+1):
            dyws = self.player.gsign * (dy-round_diff)
            # print(f"round_diff = {self.player.y}-{int(self.player.y)} + 0.5 = {round_diff}; {self.player.y} + {dyws} = {self.player.y+dyws}")
            # print(self.player.getLastJumpY() + dyws)
            if self.isPossibleForDY(dt,dyws):
                self.possible_dys += [dyws]
        # print(f"{self.__class__.__name__}: possible dys: {self.possible_dys}")
        return len(self.possible_dys) > 0

    
    def execute(self):
        dyFromPrevYWithSign = random.choice(self.possible_dys)
        self.player.fall_by(-self.player.calc_dy_traveled() + dyFromPrevYWithSign)
            
        timeUntilNextClick = self.genv.calcTimeUntilNextClick()

        return self.after_fall(timeUntilNextClick)

    @abstractmethod
    def after_fall(self, timeUntilNextClick:float) -> ActionResult: pass
    @abstractmethod
    def isPossibleForDYExtra(self, dt, dyFromPrevY, predX, predY, dtUntilLand) -> bool: pass


class ActionFallAndGravityPortal(ActionFallRandomFromLastJump):

    def __init__(self, genv:LevelGenEnv):
        super().__init__(genv, ALL_GAMEMODES_BUT_WAVE)

    def isPossible(self, dt):
        # if dt<0.5: return False
        # if self.genv.getLastNthClickActionName(1) != ActionBlackOrb.__name__ and dt<0.5: return False
        lan =self.genv.getLastNthClickActionName(1)
        if lan in {ActionBlackOrb.__name__, ActionBlueOrb.__name__}:
            if not self.player.will_reach_dy(dt, -self.player.gsign*(FALL_LIMIT-2)): 
                return False
        return super().isPossible(dt)

    def isPossibleForDYExtra(self, dt, dyFromPrevY, predX, predY, dtUntilLand):
        # print("ipfdye", dyFromPrevY)
        if dt > 0.5 and dt-dtUntilLand < 0.2: return False
        if self.player.isOnPlatform: return False
        w,h = vals.getGravityPortalHitbox("")
        # x,y = self.player.x, self.player.y
        slope = abs(self.player.vy/self.player.vx)
        if slope >= 0.7: w,h=h,w
        # print(f"{not self.player.isOnPlatform} & {self.player.vx*dt >= 3}")
        # if hitboxWillBeInPath(self.player, (predX,predY,w,h)): return False
        if self.player.hitboxInPrevPath((predX,predY,w,h)): return False
        # return self.player.vx*dt >= self.N+1
        # return abs(self.player.y-self.player.calc_y_kinematic(dt)) >= self.N
        # print("ipfdye true", dyFromPrevY)
        return True
    
    def after_fall(self, dt):
        w,h = vals.getGravityPortalHitbox("")
        x,y = self.player.x, self.player.y
        gptype = "yellow" if self.player.gsign == 1 else "blue"
        slope = abs(self.player.vy/self.player.vx)
        if slope >= 0.7:
            self.level.add_gravity_portal(x, y - self.player.gsign*(self.player.width+w)/2, gptype, rotationDeg=90*self.player.gsign)
        else:
            self.level.add_gravity_portal(x + (self.player.width+w)/2, y, gptype, rotationDeg=0)

        self.player.setTraj_hitGravityPortal()
        return ActionResult(willPlaceJumpNext=False, notAllowedActions={self.__class__.__name__})


class ActionPlaceNothing(Action):
    def __init__(self, genv:LevelGenEnv):
        super().__init__(genv, ALL_GAMEMODES, False)

    def isPossible(self, dt:float):
        if self.player.gamemode=="wave" and dt>0.7: return False
        if self.player.gamemode in {"ship"}: fall_limit = FALL_LIMIT_SHIP
        else: fall_limit = FALL_LIMIT
        if self.player.gsign==1 and self.player.y <= fall_limit+self.player.width/2 and self.player.will_hit_floor(dt): return True
        if self.player.will_reach_dy(dt, -self.player.gsign*fall_limit): return False
        return True
    
    def execute(self):
        # if self.player.gamemode in {"ship"}: 

        if self.player.isOnPlatform:
            self.genv.floorUntilNextClick()
        else:
            timeUntilNextClick = self.genv.calcTimeUntilNextClick()
            if self.player.gsign == 1 and self.player.will_hit_floor(timeUntilNextClick): # PLAYER FALLS TO FLOOR
                self.player.fall_by(-self.player.y + self.player.width/2)
                # self.player.set_trajectory(new_vy=0, new_ay=0)
                # self.player.setTraj_line(0, isInput=False)
                self.player.setTraj_hitPlatform()
                self.player.isOnPlatform = True
                timeUntilNextClick = self.genv.calcTimeUntilNextClick()
            self.player.move_t(timeUntilNextClick)
        return ActionResult(willPlaceJumpNext=True)


class ActionFallAndPlatformUntilNextClick(ActionFallRandomFromLastJump):

    def __init__(self, genv):
        super().__init__(genv, ALL_GAMEMODES_BUT_WAVE)
    

    def after_fall(self, timeUntilNextClick):
        x1 = self.player.x
        # self.player.setTraj_line(0)
        self.player.setTraj_hitPlatform()
        self.player.isOnPlatform = True
        self.player.move_t(timeUntilNextClick)
        x2 = self.player.x

        self.genv.place_floor(x1,x2)
        return ActionResult(willPlaceJumpNext=True)
    
    def isPossibleForDYExtra(self, dt, dyFromPrevY, predX, predY, dtUntilLand):
        # print(f"dyFromPrevY = {dyFromPrevY}")
        if self.player.gsign==-1 and predY<=3.5: # PLAYER IS UPSIDE DOWN AND TOO CLOSE TO THE FLOOR
            # print(f"gs==-1 and {predY}<=3.5")
            return False
        if self.player.gsign * self.player.vy < 0:
            if dtUntilLand < 0.05:
                lan = self.genv.getLastNthClickActionName(1)
                if self.player.gamemode == "cube" and "Orb" in lan:
                    return False
                if self.player.gamemode == "spider" and lan == ActionBlackOrb.__name__:
                    return False
                
        # if hitboxWillBeInPath(self.player, (predX, predY-self.player.gsign*(self.player.width+1)/2, 1, 1)):
        # if hitboxWillBeInPath(self.player, (predX, predY-self.player.gsign*(self.player.width+1)/2, 1, 1)):
        if self.player.hitboxInPrevPath((predX, predY-self.player.gsign*(self.player.width+1)/2, 1, 1)):
            # print("hitbox will be in path")
            return False

        # print("possible")
        return True


class ActionCubeFallAndBlock(Action):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, {"cube"}, False)

    def isPossible(self, dt):
        # if abs(self.player.y - self.player.calc_y_kinematic(dt)) > 4: return False
        if self.player.will_reach_dy(dt, -self.player.gsign*FALL_LIMIT): return False
        if self.player.gsign*self.player.vy >= -1.0:
            return False
        # if self.genv.jumpTsLeft[1] - self.genv.jumpTsLeft[0] < DOUBLE_CLICK_TIME_LIMIT:
        #     return False
        print("ActionCubeFallAndBlock possible")
        return True
    
    def execute(self):
        dt = self.genv.calcTimeUntilNextClick()
        self.player.move_t(dt)
        self.player.isOnPlatform = True
        self.level.add_block(self.player.x, self.player.y - self.player.gsign*(self.player.width/2 + 1/2))
        return ActionResult(willPlaceJumpNext=True)


class ActionWaveFallAndGravityPortal(Action):
    DIRECTION = 0
    def __init__(self, genv):
        super().__init__(genv, {"wave"}, False)

    def isPossible(self, dt):
        return dt>0.2
    
    def execute(self):
        tunc = self.genv.calcTimeUntilNextClick()
        gptype = "yellow" if self.player.gsign==1 else "blue"
        gpw,gph = vals.getGravityPortalHitbox(gptype)
        # fall_t = random.uniform()
        
        min_fall_time = 0.15
        fall_time = random.uniform(min(min_fall_time,tunc/2), max(tunc-min_fall_time,tunc/2))
        # self.player.setTraj_wave(-1)
        # self.player.setTraj_lineAngle(-self.player.gsign*45)
        self.player.move_t(fall_time)

        self.level.add_gravity_portal(
            self.player.x + self.player.width/2 + gpw/2/math.sqrt(2), 
            self.player.y - self.player.gsign * gpw/2/math.sqrt(2),
            gptype,
            rotationDeg = self.player.gsign*45)
        self.player.flipGravity()
        self.player.setTraj_lineAngle(-self.player.gsign*45, False)
        # self.player.setTraj_wave(-1)
        self.player.move_t(tunc-fall_time)
        
        return ActionResult(willPlaceJumpNext=True)

cat, bat = get_actions(None)
CLICK_ACTION_NAMES = [action.__class__.__name__ for action in cat]
BETWEEN_ACTION_NAMES = [action.__class__.__name__ for action in bat]
ACTION_NAME_INDS = {action_name:i for i,action_name in enumerate(CLICK_ACTION_NAMES+BETWEEN_ACTION_NAMES)}


INSTRUMENT_PREFERRED_ACTIONS = {
    "accordion": {ActionPinkPad.__name__, ActionYellowOrb.__name__, ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__,  ActionGreenOrb.__name__, }, 
    "banjo": {ActionPinkPad.__name__, ActionYellowOrb.__name__, ActionPinkOrb.__name__, ActionBlueOrb.__name__, }, 
    "cello": {ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__, }, 
    "clap": {ActionSpiderOrbUp.__name__, ActionPinkPad.__name__, ActionYellowOrb.__name__, ActionPinkOrb.__name__, ActionBlackOrb.__name__, ActionYellowPad.__name__, ActionRedPad.__name__, ActionRedOrb.__name__, }, 
    "clarinet": {ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__, }, 
    "cowbell": {ActionPinkPad.__name__, ActionYellowOrb.__name__, ActionPinkOrb.__name__, ActionBlueOrb.__name__, }, 
    "dobro": {ActionPinkPad.__name__, ActionYellowOrb.__name__, }, 
    "cymbal": {ActionYellowPad.__name__, ActionRedPad.__name__, ActionRedOrb.__name__, ActionBlackOrb.__name__, ActionPinkPad.__name__, ActionYellowOrb.__name__, }, 
    "flute": {ActionBlueOrb.__name__, ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__, }, 
    "guitar_ac": {ActionYellowPad.__name__, ActionRedPad.__name__, ActionRedOrb.__name__, ActionBlackOrb.__name__, ActionPinkPad.__name__, ActionYellowOrb.__name__, }, 
    "guitar_ba": {ActionYellowPad.__name__, ActionRedPad.__name__, ActionRedOrb.__name__, ActionBlackOrb.__name__, ActionPinkPad.__name__, ActionYellowOrb.__name__, }, 
    "guitar_el": {ActionYellowPad.__name__, ActionRedPad.__name__, ActionRedOrb.__name__, ActionBlackOrb.__name__, ActionPinkPad.__name__, ActionYellowOrb.__name__, }, 
    "harmonica": {ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__,  ActionGreenOrb.__name__, }, 
    "harmonium": {ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__,  ActionGreenOrb.__name__, }, 
    "hat": {ActionBlackOrb.__name__, ActionPinkPad.__name__, ActionYellowOrb.__name__, }, 
    "horn": {ActionBlueOrb.__name__, ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__, }, 
    "keyboard": {ActionPinkPad.__name__, ActionYellowOrb.__name__, ActionPinkOrb.__name__, ActionGreenOrb.__name__, }, 
    "kick": {ActionSpiderOrbUp.__name__, ActionBlackOrb.__name__, }, 
    "mandolin": {ActionPinkPad.__name__, ActionYellowOrb.__name__, ActionPinkOrb.__name__, ActionGreenOrb.__name__, }, 
    "organ": {ActionBlueOrb.__name__, }, 
    "piano": {ActionBlueOrb.__name__, ActionPinkOrb.__name__, }, 
    "saxophone": {}, 
    "shakers": {ActionPinkOrb.__name__, },
    "tambourine": {}, 
    "tom": {ActionBlueOrb.__name__, }, 
    "trombone": {ActionGreenOrb.__name__, ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__, }, 
    "trumpet": {ActionGreenOrb.__name__, ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__, }, 
    "ukulele": {ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__, }, 
    "vibraphone": {ActionBlueOrb.__name__, ActionPinkPad.__name__, ActionYellowOrb.__name__, }, 
    "violin": {ActionGreenOrb.__name__, ActionGreenDashOrbStraight.__name__, ActionPinkDashOrbStraight.__name__, },
}