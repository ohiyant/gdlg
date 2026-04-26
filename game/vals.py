import pandas as pd

# df_gbig = pd.read_csv('vals_files/gravity_big.csv', index_col='gamemode')
# df_gmini = pd.read_csv('vals_files/gravity_mini.csv', index_col='gamemode')
# df_g = pd.read_csv("vals/gravity.csv")
# df_tv = pd.read_csv("vals/terminal_velocity.csv")
fns = ["gravity","terminal_velocity","jump_velocity","orb_velocity","pad_velocity"]
dfs = [pd.read_csv(f"game/vals_csvs/{fn}.csv") for fn in fns]
for i,df in enumerate(dfs): dfs[i] = df.set_index([*df.columns][:-1])
df_g,df_tv,df_jv,df_ov,df_pv = tuple(dfs)

FPS = 240; DT = 1/FPS

SPEEDS = ["0.5x","1x","2x","3x","4x"]
GAMEMODES = ["cube","ship","ball","ufo","wave","robot","spider","swing"]
ORBS = ["yellow","blue","pink","green","black","red","green_dash","pink_dash","spider"]
PADS = ["yellow","blue","pink","red","spider"]

"""
"0.5x": ,
"1x":   ,
"2x":   ,
"3x":   ,
"4x":   ,

"cube":     ,
"ship":     ,
"ball":     ,
"ufo":      ,
"wave":     ,
"robot":    ,
"spider":   ,
"swing":    ,



"""
# ===================================
#   PHYSICS/MOVEMENT
# ===================================


x_speeds = { # blocks/second
    "0.5x": 8.4,
    "1x":   10.41667,
    "2x":   12.91667,
    "3x":   15.667,
    "4x":   19.2
}
def getSpeedBPS(speed:str): 
    return x_speeds[speed]


def getOrbYV(isMini:str, gamemode:str, speed:str, orbtype:str):
    return df_ov.loc[(isMini,gamemode,speed,orbtype),"orb_velocity"]

def getPadYV(isMini:bool, gamemode:str, padtype:str, ):
    return df_pv.loc[(isMini,gamemode,padtype),"pad_velocity"]


def getPlayerJumpYV(isMini:bool, gamemode:str, speed:str):
    return df_jv.loc[(isMini,gamemode,speed),"jump_velocity"]

def getG(isMini:bool, gamemode:str, speed:str): 
    return df_g.loc[(isMini,gamemode,speed), "gravity"]

def getTerminalYVelocity(isMini:bool, gamemode:str, speed:str):
    return df_tv.loc[(isMini,gamemode,speed), "terminal_velocity"]





# ===================================
#   object ids
# ===================================

BLOCK_IDS = {1}
HAZARD_IDS = {8,3610}

MINI_PORTAL_IDS = {99,101}
dct_portalId2isMini = {99:False, 101:True}
dct_isMini2portalId = {False:99, True:101}
def getMiniPortalID(isMini:bool): return dct_isMini2portalId[isMini]
def getIsMiniFromMiniPortalID(id:int): return dct_portalId2isMini[id]

GRAVITY_PORTAL_IDS = {10,11,2926}
dct_id2GravityPortalType = {10:"blue",11:"yellow",2926:"green"}
dct_gravityPortalType2id = {"blue":10,"yellow":11,"green":2926}
def getGravityPortalID(gptype:str): return dct_gravityPortalType2id[gptype]
def getGravityPortalTypeFromID(id:int): return dct_id2GravityPortalType[id]


SPEED_PORTAL_IDS = [200,201,202,203,1334]
ORB_IDS = [36,84,141,1022,1330,1333,1704,1751,3004]
PAD_IDS = [35,67,140,1332,3005]
GAMEMODE_PORTAL_IDS = [12,13,47,111,660,745,1331,1933]


dct_id2speed = {id:speed for speed,id in zip(SPEEDS,SPEED_PORTAL_IDS)}
dct_speed2id = {speed:id for speed,id in zip(SPEEDS,SPEED_PORTAL_IDS)}
dct_id2orb = {id:orbtype for orbtype,id in zip(ORBS,ORB_IDS)}
dct_orb2id = {orbtype:id for orbtype,id in zip(ORBS,ORB_IDS)}
dct_id2pad = {id:padtype for padtype,id in zip(PADS,PAD_IDS)}
dct_pad2id = {padtype:id for padtype,id in zip(PADS,PAD_IDS)}
dct_portalId2gamemode = {id:gamemode for gamemode,id in zip(GAMEMODES,GAMEMODE_PORTAL_IDS)}
dct_gamemode2portalId = {gamemode:id for gamemode,id in zip(GAMEMODES,GAMEMODE_PORTAL_IDS)}

def getSpeedPortalID(speed:str): return dct_speed2id[speed]
def getSpeedFromID(id:int): return dct_id2speed[id]
def getOrbID(orb_type:str): return dct_orb2id[orb_type]
def getOrbTypeFromID(id:int): return dct_id2orb[id]
def getPadID(pad_type:str): return dct_pad2id[pad_type]
def getPadTypeFromID(id:int): return dct_id2pad[id]
def getGamemodePortalID(gamemode:str): return dct_gamemode2portalId[gamemode]
def getGamemodeFromID(id:int): return dct_portalId2gamemode[id]


# --------
# hitboxes
# --------

WH_BLOCK = (1,1)
WH_SPIKE = (0.2,0.4)
WH_HALFSPIKE = (0.2,0.19)
WH_SMALLSPIKE = (0.13,0.25)

player_widths = { # gamemode: [big width, mini width]
    "cube":     [1.0, 0.609],
    "ship":     [1.0, 0.609],
    "ball":     [1.0, 0.609],
    "ufo":      [1.0, 0.609],
    "wave":     [0.343, 0.13], # 0.13 is an estimate
    "robot":    [1.0, 0.609],
    "spider":   [0.91, 0.609],
    "swing":    [1.0, 0.609],
}
def getPlayerWidth(gamemode:str, isMini:bool): 
    return player_widths[gamemode][isMini]


hazard_id_to_hitbox = {
    8:(0.2,0.4),
    3610:(1,1)
}
def getHazardHitbox(id:int): 
    return hazard_id_to_hitbox[id]


def getOrbHitbox(orbtype:str):
    return 1.2,1.2

def getPadHitbox(pad:str):
    return {
        "yellow": (25/30,4/30),
        "pink": (25/30, 5/30),
        "red": (29/30, 7/30),
        "blue": (25/30, 6/30),
        "spider": (0.95, 11/30),
    }[pad]


def getGamemodePortalHitbox(gamemode:str):
    return 1,3

def getGravityPortalHitbox(portal_color:str):
    return 25/30,75/30

def getSpeedPortalHitbox(speed:str):
    return {
        "0.5x": (35/30, 44/30),
        "1x": (33/30, 28/15),
        "2x": (25.5/15, 28/15),
        "3x": (32.5/15, 28/15),
        "4x": (34.5/15, 28/15)
    }[speed]


PLAYER_BLUE_HITBOX_WIDTH = 0.3