S_GRAVITY_BIG = """cube	94.041	94.041	94.041	94.041	94.041
ship	33.300	33.500	33.800	28.150	33.400
ball	55.960	56.000	56.140	57.000	55.880
ufo	39.000	39.000	39.000	39.000	39.000
robot	88.770	88.520	85.140	87.050	87.190
spider	59.000	59.000	59.000	59.000	59.000
swing	37.174	37.174	37.174	37.174	37.174
""".replace("\t",",")
S_GRAVITY_MINI = """cube	89.440	104.060	91.240	83.440	97.100
ship	38.000	37.100	39.500	38.200	38.900
ball	50.400	57.500	58.400	56.700	64.300
ufo	48.600	45.600	39.700	41.600	50.000
robot	80.700	82.300	86.200	89.000	90.300
spider	53.700	55.900	57.400	57.700	58.000
swing	50.400	57.500	58.400	56.700	64.300
""".replace("\t",",")

S_TERMINAL_VELOCITY_BIG = """cube	26.204	26.283	26.441	26.441	26.380
ship	11.200	11.558	11.300	11.300	11.300
ball	27.000	27.000	27.000	27.000	27.000
ufo	11.550	11.550	11.550	11.550	11.500
robot	26.200	26.400	26.500	26.400	26.400
spider	27.000	27.000	27.000	27.000	27.000
swing	14.461	14.461	14.461	14.461	14.461
""".replace("\t",",")
S_TERMINAL_VELOCITY_MINI = """cube	26.200	26.100	26.400	26.500	26.400
ship	13.100	13.200	13.300	13.200	13.100
ball	50.000	50.000	50.000	50.000	50.000
ufo	13.300	13.300	13.300	13.300	13.300
robot	26.100	26.200	26.400	26.200	26.300
spider	50.000	50.000	50.000	50.000	50.000
swing	14.461	14.461	14.461	14.461	14.461
""".replace("\t",",")


SPEEDS = "0.5x 1x 2x 3x 4x".split()


with open("game/vals_csvs/gravity.csv","w") as f:
    f.write("isMini,gamemode,speed,gravity")
    for s,isMini in [(S_GRAVITY_BIG,False),(S_GRAVITY_MINI,True)]: 
        rows = [row.split(",") for row in s.splitlines()]
        for row in rows:
            f.write("\n"+"\n".join(f"{isMini},{row[0]},{speed},{val}" for val,speed in zip(row[1:],SPEEDS)))
    

with open("game/vals_csvs/terminal_velocity.csv","w") as f:
    f.write("isMini,gamemode,speed,terminal_velocity")
    for s,isMini in [(S_TERMINAL_VELOCITY_BIG,False),(S_TERMINAL_VELOCITY_MINI,True)]: 
        rows = [row.split(",") for row in s.splitlines()]
        for row in rows:
            f.write("\n"+"\n".join(f"{isMini},{row[0]},{speed},{val}" for val,speed in zip(row[1:],SPEEDS)))

# JUMP VELOCITY
S_JUMP_VELOCITY_BIG = """cube	20	20	20	20	20
ball	6.25	6.25	6.25	6.25	6.25
ufo	10.6	10.6	10.6	10.6	10.6
robot	20	20	20	20	20
"""
S_JUMP_VELOCITY_MINI = """cube	20	20	20	20	20
ball	20	20	20	20	20
ufo	20	20	20	20	20
robot	20	20	20	20	20
"""

with open("game/vals_csvs/jump_velocity.csv","w") as f:
    f.write("isMini,gamemode,speed,jump_velocity")
    for s,isMini in [(S_JUMP_VELOCITY_BIG,False),(S_JUMP_VELOCITY_MINI,True)]:
        for row in s.strip().splitlines():
            row = row.split("\t")
            f.write("\n"+"\n".join(f"{isMini},{row[0]},{speed},{val}" for val,speed in zip(row[1:],SPEEDS)))

# ORB VELOCITY
S_ORB_VELOCITY_BIG = """cube	20	20	20	20	20	8.649665068	8.649665068	8.649665068	8.649665068	8.649665068	14.34515365	14.34515365	14.34515365	14.34515365	14.34515365	20	20	20	20	20	26.22127276	26.22127276	26.22127276	26.22127276	26.22127276	27.73168585	27.73168585	27.73168585	27.73168585	27.73168585
ship	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
ball	14	14	14	14	14	6.25	6.25	6.25	6.25	6.25	10.8	10.8	10.8	10.8	10.8	14	14	14	14	14	27	27	27	27	27	19	19	19	19	19
ufo	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
robot	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
spider	14.375	14.375	14.375	14.375	14.375	5.38	5.38	5.38	5.38	5.38	10.5	10.5	10.5	10.5	10.5	14.375	14.375	14.375	14.375	14.375	27.000	27.000	27.000	27.000	27.000	19.5	19.5	19.5	19.5	19.5
swing	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
"""
S_ORB_VELOCITY_MINI = """cube	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
ship	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
ball	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
ufo	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
robot	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
spider	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
swing	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20	20
"""

ORBS = "yellow blue pink green black red".split()
with open("game/vals_csvs/orb_velocity.csv","w") as f:
    f.write("isMini,gamemode,speed,orbtype,orb_velocity")
    for s,isMini in [(S_ORB_VELOCITY_BIG,False),(S_ORB_VELOCITY_MINI,True)]:
        for r,row in enumerate(s.strip().splitlines()):
            row = row.split("\t")
            gamemode = row[0]
            for c,val in enumerate(row[1:]):
                speed = SPEEDS[c%5]
                orbtype = ORBS[c//5]
                f.write(f"\n{isMini},{gamemode},{speed},{orbtype},{val}")


# PAD VELOCITY
S_PAD_VELOCITY_BIG = """cube	29.19887054	11.7	18.56924877	35.05334943
ship	13.02738178	15	8.696364758	16.5696222
ball	17.2	6.25	12	21.5
ufo	12.489996	15	9.674709298	15.16904743
robot	28.1384087	15	19.31827241	36.03203081
spider	17.65	5.38	12.34	22.1
swing	14.55659931	15	10.87266632	21.55646316
"""
S_PAD_VELOCITY_MINI = """cube	24.14723371	15	14.73114361	29.04557963
ship	15.58104233	15	7.059886685	13.23191007
ball	13.81184998	15	14.44865641	18.25562927
ufo	15.06643023	15	7.65702292	11.49926954
robot	24.89749465	15	14.92715646	27.87393406
spider	13.52054466	15	9.209234496	17.8984815
swing	17.34201949	15	8.969057922	16.25779813
"""

PADS = "yellow blue pink red".split()
with open("game/vals_csvs/pad_velocity.csv","w") as f:
    f.write("isMini,gamemode,padtype,pad_velocity")
    for i,s in enumerate([S_PAD_VELOCITY_BIG,S_PAD_VELOCITY_MINI]):
        isMini = i==1
        for row in s.strip().splitlines():
            row = row.split("\t")
            gamemode = row[0]
            for padtype,val in zip(PADS,row[1:]):
                f.write(f"\n{isMini},{gamemode},{padtype},{val}")