import base64,gzip,zlib
from Crypto.Cipher import AES
from .gdlevel import GDLevel

import platform; OSNAME = platform.system()
assert OSNAME in {"Windows","Darwin"}
# print(f"platform: {OSNAME}")
KEY = b"ipu9TUv54yv]isFMh5@;t.5w34E2Ry@{"

# https://wyliemaster.github.io/gddocs/#/topics/localfiles_encrypt_decrypt

def xor(string: str, key: int) -> str:
    return "".join(chr(ord(char) ^ key) for char in string)

def mac_remove_pad(data: bytes) -> bytes:
    last = data[-1]
    if last < 16:
        data = data[:-last]
    return data

def mac_add_pad(data: bytes) -> bytes:
    len_r = len(data) % 16
    if len_r:
        to_add = 16 - len_r
        data += to_add.to_bytes(1, "little") * to_add
    return data

def mac_decrypt_data(data: bytes) -> str:
    cipher = AES.new(KEY, AES.MODE_ECB)
    return mac_remove_pad(cipher.decrypt(data)).decode()

def mac_encrypt_data(data: str) -> bytes:
    cipher = AES.new(KEY, AES.MODE_ECB)
    return cipher.encrypt(mac_add_pad(data.encode()))

def windows_decrypt_data(data: str) -> str:
    return gzip.decompress(base64.urlsafe_b64decode(xor(data, key=11).encode())).decode()

def windows_encrypt_data(data: str) -> str:
    return xor(base64.urlsafe_b64encode(gzip.compress(data.encode())).decode(), key=11)

def decode_level(level_data): # return a decoded start level string
    return zlib.decompress(base64.urlsafe_b64decode(level_data.replace('-','+').replace('_','/').encode()), 15 | 32).decode()

############################

def get_between(s,left,right):
    if left not in s or right not in s: return
    i = s.index(left)+len(left)
    j = s[i:].index(right)+i
    return s[i:j]

def replace_between(s,left,right,ins):
    i = s.index(left)+len(left)
    j = s.index(right)
    return f"{s[:i]}{ins}{s[j:]}"


def getBetweenAndRemove(s,left,right, ret_str=True): # if ret_str==True, return s after removing left, right, and anything between
    i = s.index(left)+len(left)
    j = s[i:].index(right)+i
    betw = s[i:j]
    if not ret_str: return betw
    s = s[j+len(right):]
    return s,betw

class GDLLEditor:
    def __init__(self,ccll_path):
        self.ccll_path = ccll_path
        self.read_ccll()
    
    def read_ccll(self):
        if OSNAME == "Windows":
            xml = windows_decrypt_data(open(self.ccll_path).read())
        elif OSNAME == "Darwin":
            with open(self.ccll_path, "rb") as f:
                raw = f.read()
            xml = mac_decrypt_data(raw)
        
        n_levels = xml[:xml.index("<k>LLM_02</k>")].count("<k>kCEK</k>")
        sepxml = []
        temp_xml = xml
        for i in range(n_levels):
            j = temp_xml.index(f"<k>k_{i}</k>")
            sepxml += [temp_xml[:j]]
            temp_xml = temp_xml[j:]
        k = temp_xml.index("<k>LLM_02</k>")
        sepxml += [temp_xml[:k], temp_xml[k:]]
        self.sepxml = sepxml
    
    def inject_level(self, level: GDLevel):
        self.sepxml.insert(1, level.toXml())
        for i, level_xml in enumerate(self.sepxml[1:-1]):
            self.sepxml[i+1] = replace_between(level_xml, "<k>k_", "</k><d><k>kCEK</k>", i)
        
        if OSNAME == "Windows":
            ccll_file = open(self.ccll_path, "w")
            ccll_file.write(windows_encrypt_data("".join(self.sepxml)))
            ccll_file.close()
        elif OSNAME == "Darwin":
            with open(self.ccll_path, "wb") as f:
                f.write(mac_encrypt_data("".join(self.sepxml)))
        
        print(f'''level "{level.name}" with {len(level.all_objects)} objects injected;  {self.ccll_path} overwritten.''')

    def getDecodedLevelStartString(self,i):
        return decode_level(get_between(self.sepxml[i+1],"<k>k4</k><s>","</s>"))
    
    def xmlToGDLevel(self,level_xml):
        level_dict = {"k_": int(level_xml[5:level_xml.index("</k>")])}
        level_xml = level_xml[level_xml.index("<k>kCEK</k>")+19:]

        while "<k>" in level_xml:
            level_xml,key = getBetweenAndRemove(level_xml,"<k>","</k>")
            type_ch = level_xml[1]
            if key=="kI6":
                val = "<d><k>0</k><s>0</s><k>1</k><s>0</s><k>2</k><s>0</s><k>3</k><s>0</s><k>4</k><s>0</s><k>5</k><s>0</s><k>6</k><s>0</s><k>7</k><s>0</s><k>8</k><s>0</s><k>9</k><s>0</s><k>10</k><s>0</s><k>11</k><s>0</s><k>12</k><s>0</s><k>13</k><s>0</s></d>"
                level_xml = level_xml[235:]
            elif type_ch in "tf": # BOOLEAN
                if level_xml[:5] not in {"<t />", "<f />"}: print(level_xml)
                val = type_ch=="t"
                level_xml = level_xml[5:]
            else:
                level_xml,val = getBetweenAndRemove(level_xml,f"<{type_ch}>",f"</{type_ch}>")
                if type_ch=="i": val = int(val)
                elif type_ch=="r": val = float(val)

            level_dict[key] = val

        decLvlStartString = decode_level(level_dict["k4"])

        lname = level_dict["k2"]
        
        enc_desc = level_dict.get("k3")
        desc = "" if enc_desc is None else base64.b64decode(enc_desc).decode()

        song_id = level_dict.get("k45")
        song_id = 0 if song_id is None else int(song_id)

        song_offset = get_between(decLvlStartString, "kA13,", ",kA15")
        song_offset = 0 if song_offset is None else float(song_offset)


        level = GDLevel(name=lname, description=desc, song_id=song_id, song_offset=song_offset)
        
        fsi = decLvlStartString.index(";")+1
        start_lvl_str, object_str = decLvlStartString[:fsi], decLvlStartString[fsi:]

        print(f"object_str = {object_str}\n")
        for str_obj in object_str.split(";"):
            if not str_obj: continue
            spl = str_obj.split(",")
            print(str_obj, spl)
            level.add_object_from_level(int(spl[1]), float(spl[3])/30, float(spl[5])/30, props_str=",".join(spl[6:]))

        start_group = get_between(start_lvl_str,"kA36,",",")
        if start_group: 
            start_group = int(start_group)
            for id,x,y,props_str in level.all_objects:
                if f"57,{start_group}" in props_str:
                    level.start_y = y

        return level
    

    def getIthGDLevel(self, i:int):
        return self.xmlToGDLevel(self.sepxml[i+1])
    
    def getGDLevelByName(self, name:str):
        for level_xml in self.sepxml:
            if f"<k>k2</k><s>{name}" in level_xml:
                return self.xmlToGDLevel(level_xml)
            

if __name__=="__main__":
    ccllpath = r"C:\Users\yihao\AppData\Local\GeometryDash\CCLocalLevels.dat"
    gdlle = GDLLEditor(ccllpath)
    # lastlevel = gdlle.getGDLevelByName("layt")
    # print(gdlle.getDecodedLevelStartString(0))
    with open("cclltxt.txt", "w") as f:
        f.write("\n".join(gdlle.sepxml))