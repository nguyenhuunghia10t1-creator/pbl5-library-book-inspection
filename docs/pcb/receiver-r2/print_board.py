"""Build vector A4 masters and the illustrated Vietnamese assembly guide from board.json."""
from pathlib import Path
from math import dist
import json,os
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from parts import BOM, NH

ROOT=Path(__file__).parent
RX,DC=json.loads((ROOT/'board.json').read_text(encoding='utf8'))
INK='#163339'; GRAY='#476267'; TEAL='#006f69'; AMBER='#a64d10'; PAPER='#eef4f2'
for n,f in [('body','arial.ttf'),('bold','arialbd.ttf')]:
    pdfmetrics.registerFont(TTFont(n,str(Path(os.environ['WINDIR'])/'Fonts'/f)))

class Sheet:
    def __init__(self,name,landscape=False):
        self.w,self.h=(297,210) if landscape else (210,297)
        self.c=Canvas(str(ROOT/name),pagesize=(self.w*mm,self.h*mm),pageCompression=1)
        self.c.setTitle(name)
    def xy(self,p):return (p[0]*mm,(self.h-p[1])*mm)
    def text(self,x,y,s,size=3.4,color=INK,bold=False):
        c=self.c;c.setFillColor(HexColor(color));c.setFont('bold' if bold else 'body',size*mm)
        c.drawString(*self.xy((x,y)),str(s))
    def rect(self,x,y,w,h,fill=None,stroke=None):
        c=self.c
        if fill:c.setFillColor(HexColor(fill))
        if stroke:c.setStrokeColor(HexColor(stroke))
        c.setLineWidth(.2*mm);c.rect(x*mm,(self.h-y-h)*mm,w*mm,h*mm,fill=int(bool(fill)),stroke=int(bool(stroke)))
    def line(self,pts,color=INK,width=.25,closed=False,fill=None):
        c=self.c;path=c.beginPath();path.moveTo(*self.xy(pts[0]))
        for p in pts[1:]:path.lineTo(*self.xy(p))
        if closed:path.close()
        c.setStrokeColor(HexColor(color));c.setLineWidth(width*mm);c.setLineCap(1);c.setLineJoin(1)
        if fill:c.setFillColor(HexColor(fill))
        c.drawPath(path,stroke=1,fill=int(bool(fill)))
    def dot(self,pt,r,fill,stroke=None,width=.18):
        c=self.c
        if fill:c.setFillColor(HexColor(fill))
        if stroke:c.setStrokeColor(HexColor(stroke))
        c.setLineWidth(width*mm);c.circle(*self.xy(pt),r*mm,fill=int(bool(fill)),stroke=int(bool(stroke)))
    def page(self):self.c.showPage()
    def save(self):self.c.save()
    def head(self,tag,title,sub):
        self.text(13,13,tag,3,TEAL,True);self.text(13,24,title,6.7,INK,True);self.text(13,33,sub,3.5,GRAY)
    def foot(self,i):
        self.line([(13,self.h-12),(self.w-13,self.h-12)],'#b9cac7')
        self.text(13,self.h-6,'PBL5  /  RECEIVER R2     •     25.11.2026',2.8,GRAY)
        self.text(self.w-24,self.h-6,str(i),2.8,GRAY)
    def para(self,x,y,s,width,size=3.8,leading=5.7):
        words=s.split();line=''
        for word in words:
            trial=(line+' '+word).strip()
            if line and pdfmetrics.stringWidth(trial,'body',size)>width:
                self.text(x,y,line,size);y+=leading;line=word
            else:line=trial
        if line:self.text(x,y,line,size);y+=leading
        return y

def tf(origin,k=1):return lambda p:(origin[0]+k*p[0],origin[1]+k*p[1])
def copper(s,b,T,k=1,assembly=False):
    for r in b['traces']:
        s.line([T(q) for q in r['points']],'#b9d0c7' if assembly else '#000000',r['width']*k)
    for p in b['pads']:
        s.dot(T(p['xy']),p['od']*k/2,'#6d9285' if assembly else '#000000')
    for p in b['pads']:s.dot(T(p['xy']),(.22 if not assembly else .31)*k,'#ffffff')

def rulers(s):
    for origin,length,vertical in [((36,210),100,False),((187,77),100,True)]:
        x,y=origin;fn=lambda n:(x,y+n) if vertical else (x+n,y)
        s.line([fn(0),fn(length)],INK,.17)
        for n in range(0,101,5):
            a,b=fn(n);d=2.1 if n%10==0 else 1
            s.line([(a,b),(a+d,b) if vertical else (a,b-d)],INK,.17)
        s.text(x-1,y+length+7 if vertical else y+6,'Y 100 mm' if vertical else 'X 100 mm',2.8)
def corners(s):
    for x,dx in [(33,-1),(177,1)]:
        for y,dy in [(77,-1),(180,1)]:
            s.line([(x+2*dx,y),(x,y),(x,y+2*dy)],'#737373',.15)
def physical():
    for mode,filename in [('toner','01_Dong_ui_A4.pdf'),('drill','02_Uom_khoan_A4.pdf')]:
        s=Sheet(filename)
        s.head('PBL5  /  RX R2  •  A4  •  1:1',
               'Mẫu đồng để ủi' if mode=='toner' else 'Dưỡng ướm, khoan và cắt',
               'In 100% / Actual Size. Tắt Fit, Shrink và Mirror trong trình điều khiển máy in.')
        corners(s);rulers(s)
        for b,o in [(RX,(35,80)),(DC,(39,154.2))]:
            T=tf(o)
            if mode=='toner':copper(s,b,T)
            else:
                s.line([T(q) for q in b['outline']],TEAL,.23,True)
                for p in b['pads']:
                    pt=T(p['xy']);s.dot(pt,p['drill']/2,None,INK,.18);s.dot(pt,.09,INK)
                for p in b['mounts']:
                    pt=T(p);s.dot(pt,1.6,None,AMBER,.24);s.line([(pt[0]-1,pt[1]),(pt[0]+1,pt[1])],AMBER,.15)
                    s.line([(pt[0],pt[1]-1),(pt[0],pt[1]+1)],AMBER,.15)
                if b['name']=='RX':
                    s.text(81,85,'ĂNG-TEN',2,TEAL,True);s.text(85,146,'USB',2.4,TEAL,True)
                    s.text(70,87,'J3',2);s.text(75,87,'J1',2);s.text(101,87,'J2',2);s.text(108,87,'J4',2)
        if mode=='toner':
            s.text(35,55,'Đen = đồng giữ lại. Hoa văn đã đúng chiều cho chuyển nhiệt.',3.6,INK,True)
            s.text(35,61,'Cắt bỏ phần tiêu đề và thước, úp mặt mực áp vào đồng trần.',3.25)
            s.text(35,231,'1    Đo cả thước X và Y. Mỗi đoạn phải dài 100,0 mm trên giấy.',3.5)
            s.text(35,240,'2    Ướm ESP32 lên dưỡng 02 trước khi chuyển mực.',3.5)
            s.text(35,249,'3    Bản đồng không có đường viền. Dùng dưỡng 02 để cắt và khoan.',3.5)
        else:
            s.text(24,56,'Nhìn từ mặt lắp. Đặt bản giấy lên mặt cách điện của phíp.',3.6,INK,True)
            s.text(24,63,'Canh bằng tâm các pad góc xuyên qua phíp. Đường xanh là biên cắt.',3.3)
            s.text(24,230,'J1–J2 = 25,40 mm. Chân 1 → 19 dọc một hàng = 45,72 mm.',3.5)
            s.text(24,238,'Ăng-ten hướng lên. Góc trên trái 3V3, trên phải GND.',3.5)
            s.text(24,246,'Góc dưới trái VIN/5V, dưới phải CLK/GPIO6. So chữ trên bo thật.',3.5)
            s.text(24,254,'Lỗ bắt trụ Ø3,2 mm. Cỡ khoan từng linh kiện xem bảng hướng dẫn.',3.5)
        s.foot(1);s.save()

def label_parts(s,b,T,k):
    for ref,part in b['parts'].items():
        if part['kind']=='wire':continue
        pts=[T(b['pads'][i]['xy']) for i in part['pads']]
        x,y=pts[0]; xs,ys=zip(*pts)
        if ref in ('J1','J2','J3','J4'):
            s.text(x-2.0,y-3,ref,2.9,TEAL,True);continue
        # Place labels in nearby whitespace while leaving the eyes of the pads visible.
        boxp=(min(xs),min(ys),max(xs),max(ys))
        yield ref,boxp

def assembly(s,b,o,k):
    T=tf(o,k);s.line([T(q) for q in b['outline']],TEAL,.35,True,'#f2f6f3')
    copper(s,b,T,k,True)
    for xy in b['mounts']:s.dot(T(xy),1.6*k,'#ffffff','#758c85')
    for ref,v in b['parts'].items():
        coords=[b['pads'][i]['xy'] for i in v['pads']];xs,ys=zip(*coords)
        if v['kind'] in ('R','diode'):
            a,c=[T(q) for q in coords];s.line([a,c],'#a38c79',.25)
            cx,cy=(a[0]+c[0])/2,(a[1]+c[1])/2
            w,h=(4.8*k,1.8*k) if abs(a[0]-c[0])>abs(a[1]-c[1]) else (1.8*k,4.8*k)
            s.rect(cx-w/2,cy-h/2,w,h,fill='#f9f2e7',stroke='#a38c79')
        if v['kind'] in ('cap','ceramic'):
            a,c=[T(q) for q in coords];cx,cy=(a[0]+c[0])/2,(a[1]+c[1])/2
            if v['kind']=='cap':s.dot((cx,cy),(4.8 if ref=='C1' else 3.8)*k,None,'#9cada4')
            else:s.rect(cx-2.5*k,cy-1.2*k,5*k,2.4*k,stroke='#9cada4')
        if v['kind'] not in ('pin','socket','bts','terminal','button','npn','pmos'):continue
        off=1.25 if v['kind']!='terminal' else 2.25
        lo,hi=T((min(xs)-off,min(ys)-off)),T((max(xs)+off,max(ys)+off))
        s.rect(*lo,hi[0]-lo[0],hi[1]-lo[1],stroke='#9cada4')
    if b['name']=='RX':
        x,y=T((44.3,15));s.text(x+1,y+6,'ESP32',4,TEAL,True)
        s.text(x+1,y+12,'38 chân',3)
        s.text(x+1,y+21,'Ăng-ten ↑',3.2,TEAL);s.text(x+1,y+32,'USB ↓',3.2,TEAL)
    for ref,part in b['parts'].items():
        if part['kind']=='wire':continue
        s.dot(T(b['pads'][part['pads'][0]]['xy']),.35*k,AMBER)
    occupied=[]
    eyes=[T(p['xy']) for p in b['pads']]
    for ref,(x1,y1,x2,y2) in label_parts(s,b,T,k):
        size=2.7;w=pdfmetrics.stringWidth(ref,'bold',size)
        candidates=[(x1,y1-2),(x1,y2+4),(x2+2,y1+1),(x1-w-2,y1+1),
                    (x1-2,y1-4),(x2+1,y2+4),(x1-w-1,y2+4)]
        def penalty(q):
            x,y=q;l,r=x-.5,x+w+.5;t,bt=y-size-.25,y+.5
            return sum(5 for px,py in eyes if l-.9<px<r+.9 and t-.9<py<bt+.9)+sum(8 for a,c,d,e in occupied if not (r<a or d<l or bt<c or e<t))
        x,y=min(candidates,key=penalty)
        s.rect(x-.35,y-size,w+.7,size+.55,'#ffffff')
        s.text(x,y,ref,size,INK,True);occupied.append((x-.5,y-size,x+w+.5,y+.5))

def block(s,x,y,title,body,width=125):
    s.text(x,y,title,4.0,TEAL,True)
    return s.para(x,y+7,body,width,3.5,5.1)+4

def manual():
    s=Sheet('03_Lap_day_va_bang_mua.pdf',True)
    s.head('R2  /  LẮP LINH KIỆN','Bo điều khiển băng tải','Mặt linh kiện, ăng-ten hướng lên. Chấm cam là chân 1. Hai hàng socket J1/J2 cách nhau 25,40 mm.')
    assembly(s,RX,(30,46),1.68)
    s.text(26,177,'J1/J2 lược cái cho ESP32. J3/J4 lược đực mở rộng. Bốn lỗ góc dùng trụ M3.',3.5)
    s.text(26,185,'Bo RX 139,70 × 71,12 mm. Dùng dưỡng 02 để lấy biên khoét ăng-ten và khoảng trống đầu USB.',3.5)
    s.foot(1);s.page()
    s.head('R2  /  SƠ ĐỒ ĐẤU NGUỒN','Ba nhánh nguồn từ 12 V DC','F1 và F2 là cầu chì dây ngoài. Đặt gần điểm chia nguồn. Dòng động cơ đi trực tiếp qua BTS7960.')
    branches=[('F1  •  ĐỘNG CƠ','Nguồn 12 V → F1 → BTS B+; âm nguồn → B−. BTS M+/M− → motor.',45),
              ('F2  •  HAI BUCK','Nguồn 12 V → F2 → IN.1 trên bo DC. Âm nguồn → IN.2. OUT.1/2 → IN+/IN− của cả hai buck.',65),
              ('BUCK SERVO','Buck công suất hiện có → JS.1 (+5 V) và JS.2 (GS). S1/S2 chân 2 và 3 cấp tải, chân 1 là tín hiệu.',85),
              ('BUCK LOGIC','MP1584 5 V → JL.1 (+5 V) và JL.2 (GND). RUN đóng cấp VIN. Khi cắm USB receiver, mở RUN, ENA và ngắt tải.',105)]
    for tag,body,y in branches:
        s.rect(14,y,60,13,PAPER);s.text(17,y+8.5,tag,3.6,TEAL,True)
        s.para(79,y+5.5,body,200,3.6,5.1)
    block(s,15,133,'Bo DC • mặt linh kiện','QP dùng IRF4905. Chân 1 G, 2 D nhận +12 V sau F2, 3 S cấp hai buck. Tab kim loại cùng D. RG 10 kΩ từ G về RET. DZ 15 V có vạch K về S, đầu A về G. Cách điện tab với khung.',120)
    assembly(s,DC,(160,134),1.65)
    s.text(15,183,'GS và GND có đường đồng riêng trên RX. Nối tham chiếu qua điểm âm nguồn chung ở ngoài bo.',3.4)
    s.text(15,190,'Đo thông B− / GND logic của driver và IN− / OUT− từng buck. Nếu cách ly, bố trí dây tham chiếu theo đúng module.',3.25)
    s.foot(2);s.page()
    s.head('R2  /  CHÂN CẮM','Đấu tín hiệu và đặt jumper','Đếm từ chấm cam chân 1 trên trang 1. Với BTS, đi từng dây theo nhãn ở cả hai đầu.')
    block(s,14,48,'BTS7960 • bốn hàng nhìn từ trên','Từ hàng trên xuống, mỗi hàng đọc trái sang phải. Hàng 1 RPWM | LPWM (GND). Hàng 2 R_EN | L_EN. Hàng 3 R_IS | L_IS (cả hai bỏ trống). Hàng 4 VCC | GND. Tránh xoắn ngược cáp 2×4.',128)
    block(s,14,87,'SEL • chỉ gài một nắp','Chân 1 = 3V3, 2 = VB, 3 = VLOG 5 V. Tháo nguồn trước khi đổi. Để trống tới khi nhận dạng module và xác định VCC cho phép. ENA nối VB → hai EN khi chạy. R7 kéo EN về GND khi tháo nắp.',128)
    block(s,14,127,'PWM • GPIO18, 20 kHz','P18 → R3 → B của Q1. Hai tầng BC547B đảo hai lần. Collector Q2 có R6 kéo lên VB, emitter về GND. R2 giữ đầu vào LOW khi GPIO hở. Đo xung ở RPWM, kiểm tra LOW lúc boot và mất nguồn trước khi nối motor.',128)
    block(s,153,48,'IR1 / IR2 / IR3','Chân 1 = 3V3, 2 = GND, 3 = OUT. IR1 dùng GPIO19, tác động LOW. IR2/IR3 dự phòng GPIO32/33. Đo OUT ở cả hai trạng thái trước khi gắn ESP32. Cảm biến phải dùng được 3,3 V, mức OUT tối đa 3,3 V.',128)
    block(s,153,93,'S1 / S2 • cơ cấu gạt','Chân 1 = tín hiệu, 2 = VS, 3 = GS. S1 dùng GPIO22, S2 dự phòng GPIO25. Dùng đuôi dây đấu vít phù hợp dòng servo. Kiểm tra thứ tự từng dây theo servo thật. C1 chân 1 dương về VS, C2 chân 1 dương về VLOG.',128)
    block(s,153,138,'P18 / P19 / P22 / P23 và nút','Đóng bốn nắp để chạy firmware hiện hành. Rút nắp tương ứng trước khi đổi dây GPIO. SW nhấn nối BTN về GND; R1 kéo lên 3V3. Camera nối PC. Cầu USB–ESP-NOW là board riêng.',128)
    s.foot(3);s.page()
    s.head('R2  /  CẦU DÂY','Vị trí hàn hai đầu dây cách điện','Tọa độ mm trên mặt linh kiện, đo từ góc trên trái của khung RX. Đầu ghi tên linh kiện là đúng chân đã có sẵn.')
    def pinat(p):
        pad=min(RX['pads'],key=lambda q:dist(p,q['xy']))
        return pad['ref']+('.'+str(pad['pin']) if not pad['ref'].startswith('W') else '')
    for x,t in [(14,'Dây'),(36,'Mạch'),(71,'Mặt hàn dây'),(112,'Đầu A  •  (x, y) mm'),(197,'Đầu B  •  (x, y) mm')]:s.text(x,48,t,3.4,TEAL,True)
    for i,l in enumerate(RX['links']):
        y=57+i*7.5
        a,b=l['ends'];v=lambda p:f"{pinat(p)}   ({p[0]:.2f}, {p[1]:.2f})"
        if i%2==0:s.rect(13,y-4.9,270,7.5,PAPER)
        for x,t in [(14,l['ref']),(36,l['net']),(71,'Linh kiện' if l['side']=='top' else 'Mặt đồng'),(112,v(a)),(197,v(b))]:s.text(x,y,t,3.3)
    s.para(14,181,'Dùng dây bọc cách điện và cố định dây dài. Chỉ tuốt hai đầu. Đối với dây mặt đồng, hàn vào đúng pad ở mặt dưới rồi cố định dây. Hình ở trang sau chỉ vị trí và hướng đi.',265,3.45)
    s.foot(4);s.page()
    s.head('R2  /  ĐƯỜNG DÂY','Bản đồ cầu dây nhìn xuyên từ mặt trên','Cam = dây mặt linh kiện. Xanh dương = dây hàn mặt đồng. Khi lật bo hãy định vị lại theo giắc JL và đầu USB.')
    T=tf((32,44),1.63)
    s.line([T(q) for q in RX['outline']],TEAL,.35,True,'#f6f8f6')
    copper(s,RX,T,1.63,True)
    last=[]
    for i,l in enumerate(RX['links']):
        col=AMBER if l['side']=='top' else '#2652a0'
        pts=[T(p) for p in l['path']];s.line(pts,col,.48)
        for p in (pts[0],pts[-1]):s.dot(p,1,None,col,.4)
        x0,y0=pts[0];x,y=x0+1,y0-2
        while any(abs(x-a)<8 and abs(y-b)<3.6 for a,b in last):y-=3.7
        s.line([(x0,y0),(x,y)],col,.18)
        s.rect(x-.25,y-2.9,7.6,3.35,'#ffffff');s.text(x,y,l['ref'],2.9,col,True);last.append((x,y))
    s.text(14,176,'Dây có thể uốn dọc theo nét màu. Chừa vùng khoét ăng-ten, miệng USB, trụ bắt vít và vị trí gài jumper.',3.5)
    s.text(14,185,'Dây ở mặt đồng cần vỏ cách điện suốt chiều dài và trụ cách điện khi bắt lên khung.',3.5)
    s.foot(5);s.page()
    s.head('R2  /  BẢNG MUA','Linh kiện và chi phí cho một bộ','Giá niêm yết ngày 25/11/2026, đơn vị đồng. Bấm tên linh kiện để mở đúng trang cửa hàng.')
    for x,t in [(14,'Mặt hàng'),(108,'Dùng trên bo / đơn vị mua'),(198,'Quán'),(224,'SL mua'),(250,'Thành tiền')]:s.text(x,44,t,3.25,TEAL,True)
    total=0
    for i,(name,use,q,price,url) in enumerate(BOM):
        y=51+i*6.43;total+=q*price
        if i%2==0:s.rect(13,y-4.4,270,6.43,PAPER)
        s.text(14,y,name,3.1,TEAL);s.text(108,y,use,3.05);s.text(198,y,'N. Hiền' if url.startswith(NH) else 'Spider',3.05)
        s.text(227,y,q,3.05);s.text(250,y,f'{q*price:,}'.replace(',','.'),3.1)
        s.c.linkURL(url,(14*mm,(s.h-y-1)*mm,105*mm,(s.h-y+4)*mm),relative=0)
    s.text(14,171,'Tổng theo đơn vị mua',4,INK,True);s.text(249,171,f'{total:,} đ'.replace(',','.'),4,INK,True)
    s.para(14,180,'* Giá ống chì theo cùng dòng 5×20. Chọn định mức DC, đặc tính ngắt và dòng từng nhánh theo dây, nguồn, dòng khởi động đo được. Tổng giả định dùng lại nguồn 12 V, buck servo, ESP32, BTS, cảm biến, servo và dây hiện có. Công in, khoan, vật tư ăn mòn, dây mới và trụ tính riêng.',266,3.1,4.3)
    s.foot(6);s.page()
    s.head('R2  /  KIỂM TRA','Trước khi cấp điện và thử tải','Đã kiểm tra hình học trong tệp. Tỷ lệ máy in, vết ăn mòn, tiếp xúc, mức logic, dòng và nhiệt độ cần kiểm tra trên vật thật.')
    block(s,14,46,'1   In giấy và khoan','In trang 02 ở Actual Size 100%. Đo X/Y 100 mm và 25,40 mm giữa hai socket. Ướm ESP32, KF301, nút 2 chân, tụ và khoảng trống USB. Cắt cả hai bậc khoét ở đầu ăng-ten. Đối dấu bốn góc với chữ trên ESP32.',125)
    block(s,14,89,'2   Mũi khoan đề xuất','Header, nút và BC547B Ø1,0 mm. Trở và tụ Ø0,8 mm. Chân dây cầu Ø0,85 mm. DZ Ø0,9 mm. IRF4905 Ø1,1 mm. KF301 Ø1,3 mm. Trụ M3 Ø3,2 mm. Ướm chân trước khi khoan cả hàng.',125)
    block(s,14,140,'3   Đồng hồ • chưa cấp nguồn','Đo thông từng cầu W. Kiểm cách điện 3V3–GND, VS–GS, VLOG–GND. Khi rút RUN, JL.1 phải cách VIN. SEL tháo thì VB cách cả 3V3 và VLOG. Chưa gắn module khi đo các rail.',125)
    block(s,152,46,'4   Kiểm nguồn và nút','Motor tháo khỏi driver, ENA và RUN mở. Dùng nguồn DC giới hạn dòng, xác nhận chiều QP, đo hai đầu ra buck trước khi cắm RX. Thử RUN khi không cắm USB. Khi nạp bằng USB receiver, mở RUN và ENA, tắt nguồn tải.',130)
    block(s,152,94,'5   Kiểm driver trước khi lắp motor','Xác nhận VCC module, chọn SEL khi tắt điện. Đo EN = LOW khi mở ENA, RPWM LOW lúc boot/reset và khi tháo receiver. Dùng oscilloscope kiểm tần số 20 kHz, mức cao/thấp và duty sau Q2 tại giắc BTS. Chỉ đóng ENA để thử tải sau bước này.',130)
    block(s,152,145,'6   Thử gạt sách • M7','Đo đồng thời điện áp thấp nhất tại VS–GS ở giắc servo và 3V3–GND ở ESP32 khi gạt tải thật. Theo dõi reset, ESP-NOW, nhiệt độ đầu nối và QP. Thử theo tải lắp thực tế. Chưa có số đo nghiệm thu M7.',130)
    s.foot(7);s.page()
    s.head('R2  /  SƠ ĐỒ NGUYÊN LÝ','Mạch đệm PWM và đầu vào 12 V','VB lấy từ chân giữa SEL. Hai tầng NPN giữ nguyên cực tính PWM và cách ly điện áp kéo lên khỏi GPIO18.')
    def wire(*p):s.line(p,TEAL,.45)
    def junction(x,y):s.dot((x,y),.75,TEAL)
    def resistor(x,y,x2,y2,ref):
        wire((x,y),(x2,y2))
        if x==x2:
            cy=(y+y2)/2;s.rect(x-1.35,cy-3.3,2.7,6.6,'#ffffff',TEAL);s.text(x+2.7,cy+1,ref,2.8)
        else:
            cx=(x+x2)/2;s.rect(cx-4,y-1.3,8,2.6,'#ffffff',TEAL);s.text(cx-5,y-3.2,ref,2.8)
    def transistor(x,y,ref):
        s.dot((x,y),6.0,None,TEAL,.32);wire((x-2,y-3.2),(x-2,y+3.2))
        wire((x-6,y),(x-2,y));wire((x-2,y-1.5),(x+3,y-5),(x+3,y-7))
        wire((x-2,y+1.5),(x+3,y+5),(x+3,y+7))
        s.line([(x+2.8,y+5),(x+1.9,y+2.9),(x+.8,y+4.0)],TEAL,.3,True,TEAL)
        s.text(x+7,y+1,ref,3,INK,True)
    s.text(15,51,'GPIO18 → P18',3.4,INK,True);wire((17,63),(35,63));junction(34,63)
    resistor(35,63,72,63,'R3 10k');transistor(78,63,'Q1')
    resistor(34,63,34,87,'R2 10k');wire((34,87),(34,92),(163,92))
    wire((81,70),(81,92));junction(81,92)
    wire((81,56),(81,53),(107,53),(107,63));resistor(107,63,150,63,'R5 10k')
    resistor(81,53,81,39,'R4 1k');junction(81,53);wire((81,39),(159,39))
    transistor(156,63,'Q2');wire((159,70),(159,92));junction(159,92)
    resistor(159,56,159,39,'R6 1k');junction(159,55);wire((159,55),(206,55))
    junction(193,55);resistor(193,55,193,84,'R8 10k');wire((193,84),(193,92),(159,92))
    s.text(210,56,'RPWM → BTS chân 1',3.7,INK,True)
    s.text(112,37,'VB',3.6,TEAL,True);s.text(174,98,'GND',3.6,TEAL,True)
    s.text(17,105,'Q1/Q2 dùng BC547B, chân 1 C • 2 B • 3 E. R_IS và L_IS trên giắc BTS để hở.',3.4)
    s.line([(14,114),(283,114)],'#b9cac7')
    s.text(15,125,'Khối bảo vệ DC chỉ cấp cho hai buck',4.2,TEAL,True)
    s.rect(15,137,54,16,PAPER);s.text(19,146,'IN.1 • +12 V sau F2',3.8)
    wire((69,145),(96,145));s.rect(96,135,74,20,'#ffffff',TEAL)
    s.text(100,143,'D (2)       IRF4905       S (3)',3.8,INK,True)
    s.text(123,151,'G (1)',3.2)
    wire((170,145),(204,145));s.rect(204,137,70,16,PAPER);s.text(208,146,'OUT.1 • +12 V bảo vệ',3.8)
    wire((132,155),(132,171));junction(132,165);resistor(132,171,132,185,'RG 10k')
    wire((132,185),(68,185));s.text(15,186,'IN.2 = OUT.2 = RET',3.4)
    wire((132,165),(160,165));s.rect(160,160,46,10,'#ffffff',TEAL);s.text(163,167,'A    DZ 15 V    K',3.2)
    wire((206,165),(216,165),(216,153));s.text(224,167,'Vạch K về OUT.1',3.1)
    s.foot(8);s.page()
    s.head('R2  /  THAM CHIẾU','Hai hàng chân ESP32 và vật tư tận dụng','Mặt linh kiện, ăng-ten lên trên. J1 đi với J3; J2 đi với J4. Chân 1 ở phía ăng-ten, chân 19 ở phía USB.')
    left=[RX['pads'][i]['net'] for i in RX['parts']['J1']['pads']]
    right=[RX['pads'][i]['net'] for i in RX['parts']['J2']['pads']]
    for x,t in [(17,'Số'),(36,'J1 / J3'),(74,'J2 / J4')]:s.text(x,45,t,3.4,TEAL,True)
    for i,(a,c) in enumerate(zip(left,right),1):
        y=47+i*6.6
        if i%2:s.rect(14,y-4.5,99,6.6,PAPER)
        s.text(17,y,i,3.15);s.text(36,y,a,3.15);s.text(74,y,c,3.15)
    block(s,125,47,'Dây và giắc','Giữ dây motor và servo đang chạy nếu đầu nối, tiết diện phù hợp tải. S1/S2 là domino, cần dây chuyển có đầu đực khớp servo hoặc đuôi dây phù hợp. Dây bus mảnh chỉ dùng tín hiệu. Cách điện từng cầu W và chọn dây có đường kính lõi vừa lỗ.',151)
    block(s,125,87,'Linh kiện dự phòng','Có thể để trống IR2, IR3 và S2 đến khi bổ sung firmware. Khoan tất cả pad khi làm bo. USB receiver chỉ dùng để bảo trì; tháo RUN, ENA, rút dây tín hiệu servo chưa cấp nguồn khi nạp để tránh cấp điện qua ngõ tín hiệu.',151)
    block(s,125,128,'Dữ liệu kiểm tra','Mẫu 01 đã được xuất dưới dạng vector. Kết quả kiểm tra lại đường đồng trên PDF lưu trong verification.json. Ngoài số đo 25,40 mm do người dùng cung cấp, các đường kính, bước chân rời và khoảng hở với khung cần ướm trên dưỡng.',151)
    for i,(t,url) in enumerate([('Cọc M3 nhựa 10 mm • 1.200 đ/cọc',NH+'2206'),('Dây tín hiệu đơn • kiểm lõi trước khi mua',NH+'548'),('Phíp 100×200 mm thay thế tại Nguyễn Hiền',NH+'3128')]):
        y=166+i*6;s.text(125,y,t,3.25,TEAL);s.c.linkURL(url,(125*mm,(s.h-y-1)*mm,265*mm,(s.h-y+4)*mm))
    s.foot(9);s.save()

if __name__=='__main__':
    physical();manual()
    data=(ROOT/'board.json').read_text(encoding='utf8')
    html=(ROOT/'viewer.template.html').read_text(encoding='utf8').replace('__DATA__',data)
    (ROOT/'04_Mo_hinh_3D.html').write_text(html,encoding='utf8')
