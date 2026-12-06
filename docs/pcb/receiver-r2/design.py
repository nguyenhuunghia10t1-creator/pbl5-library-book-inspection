"""Component-side coordinates in mm, origin upper left. The placement is the editable source."""
from dataclasses import dataclass, field


@dataclass
class Board:
    name: str
    size: tuple
    outline: list
    mounts: list
    parts: dict = field(default_factory=dict)
    pads: list = field(default_factory=list)
    traces: list = field(default_factory=list)
    links: list = field(default_factory=list)

    def place(self, ref, value, nets, pos, pitch=(2.54, 0), od=1.85, drill=1.0,
              offsets=None, kind='pin'):
        ids = []
        for i, net in enumerate(nets.split()):
            dx, dy = offsets[i] if offsets else (i*pitch[0], i*pitch[1])
            xy = [round(pos[0]+dx, 3), round(pos[1]+dy, 3)]
            ids.append(len(self.pads))
            self.pads.append(dict(ref=ref, pin=i+1, net=net, xy=xy, od=od, drill=drill))
        self.parts[ref] = dict(value=value, kind=kind, pads=ids)

    def copper(self, net, width, points):
        self.traces.append(dict(net=net, width=width, points=points))


def boards():
    main = Board('RX', (139.7, 71.12),
        [(0,0),(39,0),(39,7.2),(43.8,7.2),(43.8,14),(65.4,14),(65.4,7.2),(70,7.2),(70,0),(139.7,0),(139.7,71.12),
         (65.5,71.12),(65.5,59),(43.5,59),(43.5,71.12),(0,71.12)],
        [(5.08,5.08),(134.62,5.08),(5.08,66.04),(134.62,66.04)])
    left='3V3 EN VP VN G34 G35 G32 G33 G25 G26 G27 G14 G12 GND G13 SD2 SD3 CMD VIN'
    right='GND G23 G22 TX0 RX0 G21 GND G19 G18 G5 G17 G16 G4 G0 G2 G15 SD1 SD0 CLK'
    for socket, breakout, nets, x, outer in [('J1','J3',left,41.91,35.56),('J2','J4',right,67.31,73.66)]:
        for ref, pos in [(socket,x),(breakout,outer)]:
            main.place(ref,'19P',nets,(pos,10.16),(0,2.54),kind='socket' if ref==socket else 'pin')
        for i,net in enumerate(nets.split()):
            y=round(10.16+i*2.54,3)
            main.copper(net,0.85,[(x,y),(outer,y)])
    def pins(ref,value,nets,x,y,vertical=False,kind='pin'):
        main.place(ref,value,nets,(x,y),(0,2.54) if vertical else (2.54,0),kind=kind)
    def res(ref,value,nets,x,y,vertical=False):
        main.place(ref,value,nets,(x,y),(0,7.62) if vertical else (7.62,0),2.3,.8,kind='R')
    def term(ref,nets,x,y):
        main.place(ref,'KF301',nets,(x,y),(5.08,0),3.5,1.3,kind='terminal')
    def cap(ref,value,nets,x,y,pitch,large=False):
        main.place(ref,value,nets,(x,y),(pitch,0),2.35 if large else 1.85,.8,kind='cap' if large else 'ceramic')

    # A removable signal link per installed GPIO keeps expansion and fault isolation possible.
    pins('P18','RPWM','G18 PWM_IN',82.55,30.48)
    pins('P19','IR1','G19 IR_IN',82.55,25.40)
    pins('P22','S1','G22 S1_IN',82.55,16.51)
    pins('P23','BTN','G23 BTN',82.55,10.16)
    for n,sy,ey in [('G18',30.48,30.48),('G19',27.94,25.4),('G22',15.24,16.51),('G23',12.70,10.16)]:
        main.copper(n,.85,[(73.66,sy),(76.2,sy),(78.74,ey),(82.55,ey)])
    pins('IR1','3V3 GND OUT','3V3 GND IR_IN',90.17,22.86)
    pins('IR2','3V3 GND OUT','3V3 GND G32',13.97,21.59)
    pins('IR3','3V3 GND OUT','3V3 GND G33',13.97,31.75)
    cap('C3','104','3V3 GND',19.05,13.97,2.54)
    main.place('SW','NO','BTN GND',(91.44,8.89),(5.08,0),2.55,1.0,kind='button')
    res('R1','10k','3V3 BTN',87.63,3.81)
    term('JL','VLOG GND',10.16,54.61)
    pins('RUN','VIN','VLOG VIN',24.13,55.88)
    cap('C2','470u','VLOG GND',10.16,44.45,3.5,True)
    cap('C4','104','VLOG GND',20.32,46.99,2.54)
    # Servo returns have their own copper. Common reference is at the external DC star point.
    term('JS','VS GS',119.38,64.77)
    term('S1','S1_IN VS GS',114.30,50.80)
    term('S2','G25 VS GS',114.30,39.37)
    cap('C1','1000u','VS GS',119.38,29.21,5.08,True)
    cap('C5','104','VS GS',110.49,30.48,2.54)
    for net,x in [('VS',119.38),('GS',124.46)]:
        main.copper(net,3.2,[(x,29.21),(x,64.77)])
    # A non-inverting pair produces a high level referenced to the selected driver supply.
    # BC547B legs C,B,E viewed from the flat face; splay to 2.54 mm on the paper template.
    main.place('Q1','BC547B','INV B1 GND',(91.44,36.83),kind='npn')
    main.place('Q2','BC547B','PWM_B B2 GND',(93.98,50.8),kind='npn')
    res('R2','10k','PWM_IN GND',81.28,36.83,True)
    res('R3','10k','PWM_IN B1',85.09,33.02)
    res('R4','1k','VB INV',85.09,41.91)
    res('R5','10k','INV B2',90.17,46.99)
    res('R6','1k','VB PWM_B',85.09,54.61)
    res('R7','10k','ARM GND',91.44,64.77)
    res('R8','10k','PWM_B GND',113.03,58.42,True)
    pins('SEL','3V3 / VB / 5V','3V3 VB VLOG',71.12,64.77)
    pins('ENA','ENABLE','VB ARM',83.82,63.5)
    cap('C6','104','VB GND',99.06,58.42,2.54)
    # Two adjacent 1x4 male strips. Top view matches the specified cable order.
    main.place('BTS','IBT-2','PWM_B GND ARM ARM NC_R NC_L VB GND',(105.41,58.42),
        offsets=[(c*2.54,r*2.54) for r in range(4) for c in range(2)],kind='bts')
    power=Board('DC',(42,23),[(0,0),(42,0),(42,23),(0,23)],[(3,3),(39,20)])
    power.place('IN','12V sau F2','RAW RET',(5.08,10.16),(0,5.08),3.6,1.3,kind='terminal')
    power.place('OUT','12V toi 2 buck','SAFE RET',(36.83,10.16),(0,5.08),3.6,1.3,kind='terminal')
    power.place('QP','IRF4905','GATE RAW SAFE',(16.51,10.16),(2.54,0),1.9,1.1,kind='pmos')
    power.place('RG','10k','GATE RET',(10.16,5.08),(0,12.7),2.5,.8,kind='R')
    power.place('DZ','15V','GATE SAFE',(17.78,3.81),(7.62,0),2.5,.9,kind='diode')
    power.copper('RET',3.2,[(5.08,15.24),(8,18.16),(32,18.16),(34.92,15.24),(36.83,15.24)])
    power.copper('RAW',3.2,[(5.08,10.16),(9,10.16),(12.5,13.66),(18.1,13.66)])
    power.copper('RAW',1.6,[(18.1,13.66),(19.05,12.71),(19.05,10.16)])
    power.copper('SAFE',1.6,[(21.59,10.16),(23.7,10.16)])
    power.copper('SAFE',3.2,[(23.7,10.16),(36.83,10.16)])
    return main,power
