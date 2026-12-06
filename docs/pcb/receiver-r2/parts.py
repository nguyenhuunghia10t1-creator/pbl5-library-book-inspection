"""Prices per retail buying unit. Links are to the actual two retailers."""
NH='https://dientunguyenhien.vn/show/'
SP='https://dientuspider.com/shop/product/'
def item(name,usage,units,price,sku):
    return (name,usage,units,price,(NH+sku if sku.isdigit() else SP+sku))
BOM=[
    item('Buck MP1584 cố định 5 V','1 • riêng cho logic',1,18000,'273'),
    item('IRF4905, TO-220','QP • đầu 12 V hai buck',1,5000,'irf4905'),
    item('Zener 15 V / 1 W 1N4744','DZ • vạch về SAFE',1,500,'1531'),
    item('BC547B, TO-92','Q1, Q2',2,500,'830'),
    item('Trở 10 kΩ / ¼ W','7 con • mua 1 gói 50',1,5000,'tro-14w-50-con'),
    item('Trở 1 kΩ / ¼ W','2 con • mua 1 gói 50',1,5000,'tro-14w-50-con'),
    item('Tụ hóa 1.000 µF / 16 V','C1 • nhánh servo',1,1500,'402'),
    item('Tụ hóa 470 µF / 25 V','C2 • nhánh logic',1,1200,'638'),
    item('Tụ 104 / 100 nF chân cắm','C3, C4, C5, C6',4,500,'393'),
    item('KF301-2P bước 5,08 mm','JL, JS, IN, OUT',4,1500,'604'),
    item('KF301-3P bước 5,08 mm','S1, S2',2,2000,'605'),
    item('Lược cái 1×40, 2,54 mm','cắt 2 × 19 cho J1, J2',1,2800,'586'),
    item('Lược đực 1×40, 2,54 mm','J3/J4 + tín hiệu, jumper',2,1300,'587'),
    item('Nắp jumper 2,54 mm','4 GPIO + RUN, SEL, ENA',7,300,'1232'),
    item('Nút nhấn nhả 6×6, hai chân','SW • kiểm bước trên giấy',1,800,'703'),
    item('Đế cầu chì dây 5×20','F1 motor, F2 hai buck',2,4500,'1308'),
    item('Ống chì 5×20 • giá tham chiếu','2 • chọn dòng từng nhánh*',2,800,'2383'),
    item('Phíp đồng 1 mặt 100×150 mm','1 tấm cho cả RX và DC',1,20000,'bo-dong-1-lop-10x15cm-bo-soi-t'),
]
