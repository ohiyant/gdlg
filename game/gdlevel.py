import base64,gzip,zlib,numpy as np
from . import vals

# https://wyliemaster.github.io/gddocs/#/topics/levelstring_encoding_decoding
def encode_level(level_string): # return an encoded start level string
    return base64.urlsafe_b64encode(gzip.compress(level_string.encode())).decode()
# def decode_level(level_data): # return a decoded start level string
#     return zlib.decompress(base64.urlsafe_b64decode(level_data.replace('-','+').replace('_','/').encode()), 15 | 32).decode()


def show_dict(d): print("{\n    "+",\n    ".join(f'"{k}": {v}' if type(v)!=str else f'"{k}": "{v}"' for k,v in d.items())+"\n}")

def props_str2dict(props_str:str):
    if props_str == "" or props_str is None: return {}
    props_split = props_str.replace(";","").split(",")
    return {int(k):v for k,v in zip(props_split[::2],props_split[1::2])}

class GDLevel:
    def __init__(self,
            speed_changes:list[tuple[float,str]],
            gamemode_changes:list[tuple[float,str]],

            name:str = "test",
            description:str = "",
            song_id:int = 0,
            song_offset:float = 0,

            start_y:float = 0.5, 
            # start_speed:str = "1x", 
            # start_gamemode:str = "cube", 
            start_gsign:int = 1,
            start_isMini:bool = False,
        ):
        
        self.name=name
        self.description=description
        self.song_id=song_id
        self.song_offset=song_offset
        
        self.all_objects = [] # [(id,x,y,props_dict), ...]
        
        # hitbox means tuple (x,y,w,h)
        self.blocks = set() # hitbox
        self.hazards = set() # hitbox
        self.orbs = []  # (hitbox, type, {"direction": 1/-1(spider orb only), "angle":angle (dash orbs only)})
        self.pads = [] # {"hitbox":hitbox, "type":type}
        self.gamemode_portals = set() # (hitbox, gamemode)
        self.gravity_portals = set() # (hitbox, type)
        self.speed_portals = set() # (hitbox, speed)
        self.mini_portals = set() # (hitbox, isMini)
        
        self.invalid_spikes = []

        self.used_pads = set()
        self.speed_changes = speed_changes # (time, speed)
        self.gamemode_changes = gamemode_changes # (time, gamemode)

        self.start_y = start_y
        self.start_gamemode = self.gamemode_changes[0][1]
        self.start_speed = self.speed_changes[0][1]
        self.start_gsign = start_gsign
        self.start_isMini = start_isMini

        # self.add_speed_change(0, self.start_y, 0, self.start_speed)
        # self.add_gamemode_change(0, self.start_y, 0, self.start_gamemode)
        self.add_gamemode_change(0, self.start_y, 0, self.start_gamemode)
        self.add_speed_change(0, self.start_y, 0, self.start_speed)
        self.gamemode_changes.pop(0)
        self.speed_changes.pop(0)
        
    
    # def append_object(self, id:int, x:float, y:float, props_str:str=""):# props_dict:dict = None):
    #     # if props_dict is None: props_dict = {}
    #     # self.all_objects += [(id,x,y,props_dict)]
    #     self.all_objects += [(id,x,y,props_str)]

    def make_props_str(self, scalex:float=1, scaley:float=1, rotation:int=0):
        sl = []
        assert rotation % 15 == 0
        if scalex != 1: sl += [f"128,{scalex}"]
        if scaley != 1: sl += [f"129,{scaley}"]
        if rotation != 0: sl += [f"6,{rotation}"]
        return ",".join(sl)


    def add_hitbox_object(self, id:int, x:float, y:float, scalex:float=1, scaley:float=1, rotation:int=0, addtl_props_str:str=None):
        # sl = []
        # assert rotation % 90 == 0
        # if scalex != 1: sl += [f"128,{scalex}"]
        # if scaley != 1: sl += [f"129,{scaley}"]
        # if rotation != 0: sl += [f"6,{rotation}"]
        # props_str = ",".join(sl)
        props_str = self.make_props_str(scalex,scaley,rotation)
        if addtl_props_str is not None: 
            assert addtl_props_str[0] in "1234567890"
            if props_str: props_str += ","
            props_str += f"{addtl_props_str}"
            # print(props_str)
        self.all_objects += [(id,x,y,props_str)]


    def add_object_from_level(self, id:int, x:float, y:float, props_str:str=None): #, props_dict:dict=None):
        # ADD ONE OBJECT TO all_objects AND CORRESPONDING OBJECT CATEGORY (IF APPLICABLE)
        
        # self.append_object(id,x,y,props_str)
        props_dict = props_str2dict(props_str)
        
        scalex = float(props_dict[128]) if 128 in props_dict else 1
        scaley = float(props_dict[129]) if 129 in props_dict else 1

        if id in vals.BLOCK_IDS:
            # print(f"added block id={id}")
            self.add_block(x,y,scalex,scaley)
        
        elif id in vals.HAZARD_IDS:
            # print(f"added hazard id={id}")
            w,h = vals.getHazardHitbox(id)
            self.add_spike(x,y,w*scalex,h*scaley)

        elif id in vals.PAD_IDS:
            # print(f"added pad id={id}")
            self.add_pad(x,y,vals.getPadTypeFromID(id),scalex,scaley)

        elif id in vals.ORB_IDS:
            # print(f"added orb id={id}")
            orbtype = vals.getOrbTypeFromID(id)
            if orbtype == "spider": 
                # INCOMPLETE: GET SPIDER ORB DIRECTION
                direction = 1
                self.add_orb(x,y,orbtype,scalex,scaley, direction=direction)
            elif orbtype in {"green_dash", "purple_dash"}:
                # INCOMPLETE: GET DASH ORB ANGLE
                angle = 0 
                self.add_orb(x,y,orbtype,scalex,scaley, angle=angle)
            else:
                self.add_orb(x,y,orbtype,scalex,scaley)
        
        elif id in vals.GAMEMODE_PORTAL_IDS:
            gamemode = vals.getGamemodeFromID(id)
            self.add_gamemode_portal(x,y,gamemode,scalex,scaley)

        elif id in vals.MINI_PORTAL_IDS:
            isMini = vals.getIsMiniFromMiniPortalID(id)
            self.add_mini_portal(x,y,isMini,scalex,scaley)

        elif id in vals.SPEED_PORTAL_IDS:
            speed = vals.getSpeedFromID(id)
            self.add_speed_change(x,y,speed,scalex,scaley)

        elif id in vals.GRAVITY_PORTAL_IDS:
            gptype = vals.getGravityPortalTypeFromID(id)
            self.add_gravity_portal(x,y,gptype,scalex,scaley)

        else:
            self.all_objects += [(id,x,y,props_str)]

    def add_block(self, x:float, y:float, scalex:float=1, scaley:float=1):
        self.blocks |= {(x,y,scalex,scaley)}
        self.add_hitbox_object(1,x,y,scalex,scaley, addtl_props_str="135,1")
        self.add_hitbox_object(211,x,y,scalex,scaley)

    def add_spike(self, x:float, y:float, rotation:int=0, scalex:float=1, scaley:float=1):
        """
        rotation = degrees clockwise / 180
        """
        self.hazards |= {(x,y,0.2*scalex,0.4*scaley)}
        self.add_hitbox_object(8,x,y, scalex, scaley, rotation)
        

    def add_orb(self, x:float, y:float, orbtype:str, scalex:float=1, scaley:float=1, direction:int=None, angle:float=None):
        w,h = vals.getOrbHitbox(orbtype)
        hitbox = x,y,w*scalex,h*scaley
        # if orbtype == "spider": 
        #     self.orbs += [{"hitbox":hitbox,"type":orbtype,"direction":direction}]
        # elif orbtype in {"green_dash", "purple_dash"}: 
        #     self.orbs += [{"hitbox":hitbox,"type":orbtype,"angle":angle}]
        # else: 
        self.orbs += [{"hitbox":hitbox,"type":orbtype,}]
        rotation = 0
        if direction==-1: rotation = 180
        self.add_hitbox_object(vals.getOrbID(orbtype),x,y,scalex,scaley, rotation)

    def add_pad(self, x:float, y:float, padtype:str, scalex:float=1, scaley:float=1, direction:int=None):
        w,h = vals.getPadHitbox(padtype)
        # self.pads |= {((x,y,w,h), padtype)}
        # if padtype == "spider":
        #     assert direction in {-1,1}
        #     self.pads += [{"hitbox":(x,y,w,h), "type":padtype, "direction":direction}]
        # else: 
        rotation = 0 if direction==1 else 180
        self.pads += [{"hitbox":(x,y,w,h), "type":padtype}]
        self.add_hitbox_object(vals.getPadID(padtype),x,y,scalex,scaley, rotation=rotation)
        

    def add_gravity_portal(self, x:float, y:float, gptype:str, rotationDeg:int=0, scalex:float=1, scaley:float=1):
        w,h = vals.getGravityPortalHitbox("")
        if rotationDeg%2==1: hitbox = (x,y,h*scaley,w*scalex)
        else: hitbox = (x,y,w*scalex,h*scaley)
        self.gravity_portals |= {(hitbox, gptype)}
        self.add_hitbox_object(vals.getGravityPortalID(gptype), x,y,scalex,scaley, rotationDeg)


    def add_speed_change(self, playerX:float, y:float, playerW:float, speed:str):
        w,h = vals.getSpeedPortalHitbox(speed)
        x =  playerX + w/2 + playerW/2
        self.speed_portals |= {((x,y,w,h),speed)}
        self.add_hitbox_object(vals.getSpeedPortalID(speed), x,y)

    def add_gamemode_change(self, playerX:float, y:float, playerW:float, gamemode:str):
        w,h = vals.getGamemodePortalHitbox(gamemode)
        x =  playerX + w/2 + playerW/2
        self.gamemode_portals |= {((x,y,w,h),gamemode)}
        self.add_hitbox_object(vals.getGamemodePortalID(gamemode), x,y, addtl_props_str="111,1")
        

    def add_mini_portal(self, x:float, y:float, isMini:bool, scalex:float=1, scaley:float=1, isRotated:bool=False):
        w,h = vals.getGravityPortalHitbox("")
        if isRotated: hitbox = (x,y,h*scaley,w*scalex)
        else: hitbox = (x,y,w*scalex,h*scaley)
        self.mini_portals |= {(hitbox,isMini)}
        self.add_hitbox_object(vals.getMiniPortalID(isMini), x,y,scalex,scaley)
        


    
    def place_pillar(self, x:float, floor_y:float, gsign:int, height=10, top=False):
        assert gsign in {-1,1}
        ify = int(floor_y+0.5)-0.5
        if gsign==1: bys = np.arange(ify-height, floor_y, 1)
        else: bys = np.arange(ify+1, ify+height, 1)

        for y in bys: self.add_block(x,y)
        if top: self.add_block(x,floor_y)
        

    def toXml(self):
        """
        Converts the level into an XML that can be injected into the user's local game data\n
        `start_group` is the group assigned to the object that controls the starting y position of the player in the level.
        """
        start_group = 1

        # The level start string contains the song offset and start group
        levelStartStr = f"kS38,1_40_2_125_3_255_11_255_12_255_13_255_4_-1_6_1000_7_1_15_1_18_0_8_1|1_0_2_102_3_255_11_255_12_255_13_255_4_-1_6_1001_7_1_15_1_18_0_8_1|1_0_2_102_3_255_11_255_12_255_13_255_4_-1_6_1009_7_1_15_1_18_0_8_1|1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1002_5_1_7_1_15_1_18_0_8_1|1_40_2_125_3_255_11_255_12_255_13_255_4_-1_6_1013_7_1_15_1_18_0_8_1|1_40_2_125_3_255_11_255_12_255_13_255_4_-1_6_1014_7_1_15_1_18_0_8_1|1_255_2_225_3_161_11_255_12_255_13_255_4_-1_6_1005_5_1_7_1_15_1_18_0_8_1|1_255_2_225_3_161_11_255_12_255_13_255_4_-1_6_1006_5_1_7_1_15_1_18_0_8_1|1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1004_7_1_15_1_18_0_8_1|1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1010_7_1_15_1_18_0_8_1|1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1007_7_1_15_1_18_0_8_1|1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1003_7_1_15_1_18_0_8_1|1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1012_7_1_15_1_18_0_8_1|1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1011_7_1_15_1_18_0_8_1|,kA13,{str(self.song_offset)},kA15,0,kA16,0,kA14,,kA6,0,kA7,0,kA25,0,kA17,0,kA18,0,kS39,0,kA2,0,kA3,0,kA8,0,kA4,0,kA9,0,kA10,0,kA22,0,kA23,0,kA24,0,kA27,1,kA40,1,kA41,1,kA42,1,kA28,0,kA29,0,kA31,1,kA32,1,kA36,{start_group},kA43,0,kA44,0,kA45,1,kA46,0,kA33,1,kA34,1,kA35,0,kA37,1,kA38,1,kA39,1,kA19,0,kA26,0,kA20,0,kA21,0,kA11,0;"
        
        # BUILD OBJECTS STRING
        objectsStr = ""
        for id,x,y,props_str in self.all_objects:
            objectsStr += f"1,{id},2,{x*30},3,{y*30}"
            if props_str: objectsStr += f",{props_str}"
            # if props: objectsStr += ","+",".join(f"{k},{v}" for k,v in props.items())
            objectsStr += ";"

        # ADD START OBJECT TO CONTROL THE PLAYER'S STARTING Y POSITION
        objectsStr += f"1,3802,2,-15,3,{self.start_y*30},57,{start_group},155,1;"

        # ADD levelStartStr AND objectsStr AND ENCODE THE STRING
        startLevelString = encode_level(levelStartStr+objectsStr)

        # MAKE LEVEL INTO PYTHON DICTIONARY
        lvl_dict = {
            "kCEK":4,
            "k2":self.name,
            "k3":str(base64.b64encode(self.description.encode()))[2:-1],
            "k4":startLevelString,
            "k13":True, "k16":1, "k21":2,
            "k45":self.song_id,
            'k101': '0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0', 'k11': 499, 'k80': 13, 'k27': 499, 'k50': 45, 'k47': True, 'kI1': 0, 'kI2': 0, 'kI3': 1, "kI6": "<d><k>0</k><s>0</s><k>1</k><s>0</s><k>2</k><s>0</s><k>3</k><s>0</s><k>4</k><s>0</s><k>5</k><s>0</s><k>6</k><s>0</s><k>7</k><s>0</s><k>8</k><s>0</s><k>9</k><s>0</s><k>10</k><s>0</s><k>11</k><s>0</s><k>12</k><s>0</s><k>13</k><s>0</s></d>"
        }

        # CONVERT THE PYTHON DICTIONARY INTO CORRECT XML FORMAT 
        xml = "<k>k_0</k><d>"
        for k,v in lvl_dict.items():
            if k=="kI6": xml += "<k>kI6</k>"+v 
            else:
                vtype = type(v)
                if vtype==bool: valtag=f"<{'ft'[v]} />"
                else:
                    typech = {str:"s", int:"i", float:"r"}[vtype]
                    valtag = f"<{typech}>{v}</{typech}>"
                xml += f"<k>{k}</k>{valtag}"
        return xml+"</d>"
