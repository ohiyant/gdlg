import copy,numpy as np

from game.gdlevel import GDLevel
# from game.gdplayer_sim import GDPlayerSim
from gen.gdplayer_est import GDPlayerEstimate
from game.gdLLEditor import GDLLEditor
import game.vals as vals


####################
## pygame display ##
####################

import os; os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "hide"; import pygame
import math

def show_level_with_pygame(level:GDLevel, input_pos:list[tuple]=None, path:list[tuple]=None):
    SCALE = 40
    COLOR_GROUND = 0,0,0
    COLOR_OUTLINES = 0,0,0
    COLOR_BLOCK = 0,0,255
    COLOR_SPIKE = 255,0,0
    COLOR_PLAYER = 0,255,0
    COLOR_BG = 40,125,255

    COLORS = {
        "yellow": (255,255,0),
        "pink": (255,93,241),
        "red": (255,64,54),
        "blue": (22, 255, 255),
        "green": (102, 255, 80),
        "black": (30, 31, 33),
        "spider": (237, 92, 255),
    }
    COLORS["green_dash"] = COLORS["green"]
    COLORS["pink_dash"] = COLORS["pink"]
    PAD_COLORS = COLORS
    ORB_COLORS = PAD_COLORS

    W,H = 1000,400

    PLAYER_COLORS = {
        "cube":(68,255,82),
        "ship":(253, 86, 250),
        "ball":(255, 46, 0),
        "ufo":(255, 150, 4),
        "wave":(0, 201, 251),
        "robot":(252, 254, 255),
        "spider":(103, 11, 250),
        "swing":(250, 250, 71)
    }

    MINI_PORTAL_COLORS = {
        False: (0, 254, 34),
        True: (255, 114, 254)
    }
    # pads = level.pads | level.used_pads

    pygame.init()
    screen = pygame.display.set_mode((W,H))
    clock = pygame.time.Clock()
    
    # Camera position and zoom
    camera_x = 0
    camera_y = 300+SCALE*level.start_y
    zoom = 1.0

    # Mouse dragging state
    dragging = False
    last_mouse_pos = (0, 0)
    follow_player = True  # Track whether camera should follow player
    
    def screen_coords(x, y):
        return (int(x * SCALE * zoom + camera_x), int(camera_y - y * SCALE * zoom))

    def screen_rect(x,y,w,h):
        screen_x = int((x-w/2) * SCALE * zoom + camera_x)
        screen_y = int(camera_y - (y+h/2) * SCALE * zoom)
        screen_w = int(w * SCALE * zoom)
        screen_h = int(h * SCALE * zoom)
        return pygame.Rect(screen_x, screen_y, screen_w, screen_h)
    
    def is_visible(x, y, w, h):
        """Check if an object is visible on screen"""
        screen_x = (x - w/2) * SCALE * zoom + camera_x
        screen_y = camera_y - (y + h/2) * SCALE * zoom
        screen_w = w * SCALE * zoom
        screen_h = h * SCALE * zoom
        
        # Check if rectangle overlaps with screen
        return not (screen_x + screen_w < 0 or 
                   screen_x > W or 
                   screen_y + screen_h < 0 or 
                   screen_y > H)

    t = 0
    clicked = False
    while not clicked:
        for event in pygame.event.get():
            if event.type == pygame.MOUSEBUTTONDOWN:
                clicked = True

    running = True
    while running:
        clock.tick(240)
        screen.fill(COLOR_BG)

        for event in pygame.event.get():
            if event.type == pygame.QUIT: 
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:  # Left mouse button
                    dragging = True
                    follow_player = False  # Stop following when user drags
                    last_mouse_pos = event.pos
                elif event.button == 4:  # Scroll up
                    # Zoom in towards mouse position
                    mouse_x, mouse_y = pygame.mouse.get_pos()
                    old_zoom = zoom
                    zoom *= 1.1
                    zoom = min(zoom, 5.0)  # Max zoom
                    # Adjust camera to zoom towards mouse
                    camera_x = mouse_x - (mouse_x - camera_x) * (zoom / old_zoom)
                    camera_y = mouse_y - (mouse_y - camera_y) * (zoom / old_zoom)
                elif event.button == 5:  # Scroll down
                    # Zoom out from mouse position
                    mouse_x, mouse_y = pygame.mouse.get_pos()
                    old_zoom = zoom
                    zoom *= 0.9
                    zoom = max(zoom, 0.1)  # Min zoom
                    # Adjust camera to zoom from mouse
                    camera_x = mouse_x - (mouse_x - camera_x) * (zoom / old_zoom)
                    camera_y = mouse_y - (mouse_y - camera_y) * (zoom / old_zoom)
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    dragging = False
            elif event.type == pygame.MOUSEMOTION:
                if dragging:
                    dx = event.pos[0] - last_mouse_pos[0]
                    dy = event.pos[1] - last_mouse_pos[1]
                    camera_x += dx
                    camera_y += dy
                    last_mouse_pos = event.pos

        # Ground rect that always covers bottom of screen at y=0 and below
        ground_y_screen = int(camera_y)  # y=0 in world coords
        ground_rect = pygame.Rect(0, ground_y_screen, W, H - ground_y_screen)
        pygame.draw.rect(screen, color=COLOR_GROUND, rect=ground_rect)
        
        
        if path:
            for x,y in path:
                gamemode = "cube"
                # x,y = player.x,player.y
                if is_visible(x, y, 0.1, 0.1):
                    # pygame.draw.rect(screen, color=PLAYER_COLORS[gamemode], rect=screen_rect(x,y,0.1,0.1))
                    # pygame.draw.rect(screen, color=PLAYER_COLORS[gamemode], rect=screen_rect(x,y,1,1))
                    # pygame.draw.rect(screen, color=(255,255,255), rect=screen_rect(x,y,0.3,0.3))
                    pygame.draw.rect(screen, color=(255,255,255), rect=screen_rect(x,y,1,1))


        bt = 0.1
        for hitbox in level.blocks:
            if is_visible(*hitbox):
                x,y,w,h = hitbox
                pygame.draw.rect(screen, color=COLOR_OUTLINES, rect=screen_rect(x,y,w,h))
                pygame.draw.rect(screen, color=COLOR_BLOCK, rect=screen_rect(x,y,w-bt,h-bt))

        for hitbox in level.hazards:
            if is_visible(*hitbox):
                x,y,w,h = hitbox
                pygame.draw.rect(screen, color=COLOR_SPIKE, rect=screen_rect(x,y,w,h))

        invscol = 235, 52, 180
        for hitbox in level.invalid_spikes:
            if is_visible(*hitbox):
                x,y,w,h = hitbox
                pygame.draw.rect(screen, color=invscol, rect=screen_rect(x,y,w,h))

        
        for pad in level.pads:
            hitbox,padtype = pad["hitbox"], pad["type"]
            if is_visible(*hitbox):
                x,y,w,h = hitbox
                pygame.draw.rect(screen, color=PAD_COLORS[padtype], rect=screen_rect(x,y,w,h))

        for orb in level.orbs:
            hitbox = orb["hitbox"]
            if is_visible(*hitbox):
                x,y,w,h = hitbox
                pygame.draw.rect(screen, ORB_COLORS[orb["type"]], screen_rect(x,y,w,h))

        for hitbox,gamemode in level.gamemode_portals:
            if is_visible(*hitbox):
                x,y,w,h = hitbox
                pygame.draw.rect(screen, tuple(max(0,x-50) for x in PLAYER_COLORS[gamemode]), screen_rect(x,y,w,h))

        for hitbox,gptype in level.gravity_portals:
            if is_visible(*hitbox):
                color = {"yellow":(216, 237, 72),"blue":(124, 229, 225),"green":(51, 232, 91)}[gptype]
                pygame.draw.rect(screen, color, screen_rect(*hitbox))

        for hitbox,isMini in level.mini_portals:
            if is_visible(*hitbox):
                color = {False: (0, 254, 34), True: (255, 114, 254)}[isMini]
                pygame.draw.rect(screen, color, screen_rect(*hitbox))

        for hitbox,speed in level.speed_portals:
            if is_visible(*hitbox):
                color = {"0.5x":(253, 231, 0), "1x":(17, 248, 254), "2x":(63, 249, 26), "3x":(251, 136, 255), "4x":(254, 32, 30)}[speed]
                pygame.draw.rect(screen, color, screen_rect(*hitbox))

        if input_pos:
            # orange click indicators
            for (x1,y1) in input_pos:
                if is_visible(x1, y1, 0.2, 0.2):
                    pygame.draw.rect(screen, (255,127,0), screen_rect(x1,y1,0.2,0.2))
                # if is_visible(x2, y2, 0.2, 0.2):
                #     pygame.draw.rect(screen, (0,0,0), screen_rect(x2,y2,0.2,0.2))
            
        # if simdata: 
        #     t = min(t+1, len(path))
        pygame.display.flip()

    pygame.quit()


# def sim(level:GDLevel, inputs:list[float]):
#     if sorted(inputs) != inputs: raise ValueError(f"inputs {inputs} not in ascending order")
#     # if inputType not in "tx": raise ValueError(f"inputType {inputType} not in {{'t', 'x'}}")

#     player = GDPlayerSim(level)
    
#     path = []
#     frame_data = []
#     input_poss = []
    
#     if level.all_objects: 
#         endX = max(x for id,x,y,props in level.all_objects) + 20
#     elif level.blocks:
#         endX = max(x for x,y,w,h in level.blocks) + 20
#     else: endX = 40
    
#     input_frames = [math.ceil(t*240) for t in inputs]
#     click_frames = {*input_frames[::2]}
#     release_frames = {*input_frames[1::2]}
#     # frame_n = 0
#     # print(click_fram`es, release_frames)

#     while True:
#         path += [(player.x,player.y)]
#         frame_data += [copy.copy(player)]
#         if player.isDead: break
#         if player.x > endX: break

#         isClick = player.frame in click_frames
#         isRelease = player.frame in release_frames
#         if isClick or isRelease:
#             input_poss += [(player.x,player.y)] 
#         player.tick(isClick, isRelease)
            


#     # return frame_data, player.isDead
#     return {
#         "path": path,
#         "frame_data":frame_data,
#         "isDead":player.isDead,
#         "input_pos":input_poss,
#     }




def mark_path(level:GDLevel, path):
    for x,y in path:
        level.add_object_from_level(211, x, y, '155,2,32,0.1')
    # for x,y in simdata["input_pos"]:
    #     level.add_object_from_level(211, x, y, '155,2,32,0.5')


def make_inputs_simple(click_times:list, click_length:float=0.3):
    # for ct in click_times: print([ct,ct+click_length])
    things = []
    for ct in click_times:
        things += [ct,ct+click_length]
    return things
    # return sum([ct,ct+click_length] for ct in click_times)


if __name__=="__main__":
    print("reading CCLL..")
    gdlle = GDLLEditor(r"C:\Users\yihao\AppData\Local\GeometryDash\CCLocalLevels.dat")
    start_y = 20.5-0.05
    gamemode = "spider"
    level = GDLevel(
        speed_changes=[(0,"1x")],
        gamemode_changes=[(0,gamemode)],
        start_y = start_y,
        name=f"{gamemode} gtest",
    )
    player = GDPlayerEstimate(level)
    dx = 1.5+3
    
    player.set_trajectory(vy=0, ay=0)
    player.move_x(1.5)
    player.setTraj_jump(0)
    player.move_t(dx-1.5)
    level.add_block(0.5,start_y-1)

    # input_pos = [(player.calcXYAtT(tp[0]),player.calcXYAtT(tp[1])) for tp in test_inputs]
    path = [player.calcXYAtT(t) for t in np.arange(0, 5, 1/240)]
    # show_level_with_pygame(level, input_pos=[], path=path)
    mark_path(level, path)
    print("injecting...")
    gdlle.inject_level(level)

