import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

const mm = (x, y, h) => new T.Vector3(x, h, y);
const paint = (color, metalness=0, roughness=.55) => new T.MeshStandardMaterial({color, metalness, roughness});
const metal=paint(0xc6cac8,.62,.3), brass=paint(0xc49145,.62,.38), ink=paint(0x212827), black=paint(0x303638);
const boardGreen=paint(0x173c37), blue=paint(0x2276a5,.06,.4);
function mesh(parent, geometry, mat, x=0, y=0, h=0) {
  const obj=new T.Mesh(geometry,mat); obj.position.copy(mm(x,y,h)); parent.add(obj); return obj;
}
function box(parent,mat,x,y,h,w,d,t) { return mesh(parent,new T.BoxGeometry(w,t,d),mat,x,y,h); }
function tube(parent,mat,a,b,r,n=16) {
  const from=mm(...a), to=mm(...b), axis=to.clone().sub(from);
  const o=mesh(parent,new T.CylinderGeometry(r,r,axis.length(),n),mat);
  o.position.copy(from).add(to).multiplyScalar(.5);
  o.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),axis.normalize()); return o;
}
function disc(parent,mat,x,y,h,r,t,n=28) {return mesh(parent,new T.CylinderGeometry(r,r,t,n),mat,x,y,h);}
function canvasTexture(canvas) {
  const t=new T.CanvasTexture(canvas); t.colorSpace=T.SRGBColorSpace; t.anisotropy=8; return t;
}
function sheet(parent,mat,x,y,w,d,h,bottom=false) {
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute([0,0,0,w,0,0,w,0,d,0,0,d],3));
  g.setAttribute('uv',new T.Float32BufferAttribute([0,1,1,1,1,0,0,0],2));
  g.setIndex(bottom?[0,1,2,0,2,3]:[0,2,1,0,3,2]);g.computeVertexNormals();
  return mesh(parent,g,mat,x,y,h);
}
function labelPlate(parent,x,y,w,d,h,draw) {
  const c=document.createElement('canvas'); c.width=Math.round(w*18);c.height=Math.round(d*18);
  const ctx=c.getContext('2d');ctx.scale(18,18);
  draw(ctx);
  return sheet(parent,new T.MeshStandardMaterial({map:canvasTexture(c),transparent:true,alphaTest:.18,roughness:.75}),x,y,w,d,h);
}
function roundBoard(parent,w,d,holes,thickness,mat) {
  const s=new T.Shape();s.moveTo(0,0);s.lineTo(w,0);s.lineTo(w,-d);s.lineTo(0,-d);s.closePath();
  for(const [x,y,diam] of holes){const p=new T.Path();p.absarc(x,-y,diam/2,0,Math.PI*2,true);s.holes.push(p);}
  const g=new T.ExtrudeGeometry(s,{depth:thickness,bevelEnabled:false,curveSegments:8});g.rotateX(-Math.PI/2);
  return mesh(parent,g,mat,0,0,-thickness);
}
function from64(s,Type){return new Type(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer);}
function loadPackages(data) {
  const result={};
  for(const [key,parts] of Object.entries(data)){
    const buckets=new Map();
    for (const [name,color,pos,idx] of parts){
      const geo=new T.BufferGeometry();
      geo.setAttribute('position',new T.BufferAttribute(from64(pos,Float32Array),3));
      geo.setIndex(new T.BufferAttribute(from64(idx,Uint32Array),1));geo.computeVertexNormals();
      if(!buckets.has(name))buckets.set(name,{color,geos:[]});
      buckets.get(name).geos.push(geo);
    }
    const obj=new T.Group();
    for(const [name,{color,geos}] of buckets){
      const metallic=/PIN|COPPER|MET-/.test(name);
      const mat=paint(new T.Color().setRGB(...color,T.SRGBColorSpace),metallic?.45:.04,metallic?.35:.55);
      if(key==='fuse' && name==='RES-THT-01')mat.color.set(0x323b3c);
      const g=mergeGeometries(geos);
      if(key==='fuse' && name==='RES-THT-01'){
        // Show the open cradle. Keep the library base/pins and expose the removable cartridge.
        const points=g.getAttribute('position'), source=g.index.array, visible=[];
        for(let i=0;i<source.length;i+=3){
          const a=source[i],b=source[i+1],c=source[i+2];
          if(Math.max(points.getZ(a),points.getZ(b),points.getZ(c))<=3.35)visible.push(a,b,c);
        }
        g.setIndex(visible);
      }
      g.rotateX(-Math.PI/2);
      mesh(obj,g,mat);
    }
    result[key]=obj;
  }
  return result;
}
const cssColor='#493a21';
export async function createAssembly(data) {
  const pcb=new T.Group();pcb.name='PBL5_Receiver_V2';
  const entries=new Map(),kits=loadPackages(data.models),pads=data.pads;
  function part(id,label,detail,category){
    const group=new T.Group();group.name=id;group.userData={ref:id,label,detail,category};pcb.add(group);entries.set(id,group);return group;
  }
  function cad(group,kind,x,y,h=0,theta=0) {
    const obj=kits[kind].clone();obj.position.copy(mm(x,y,h));obj.rotation.y=-theta*Math.PI/180;group.add(obj);return obj;
  }
  function between(group,kind,i,j,length) {
    const [x,y]=pads[i],[xx,yy]=pads[j], len=Math.hypot(xx-x,yy-y);
    return cad(group,kind,x+(xx-x)*(1-length/len)/2,y+(yy-y)*(1-length/len)/2,0,Math.atan2(yy-y,xx-x)*180/Math.PI);
  }
  const base=part('PCB','Phíp FR-4 một mặt','142 × 88 mm · 154 pad hàn · 4 lỗ M3. Mặt đồng lấy từ trang 1 của PDF. Độ dày phíp minh họa 1,6 mm.','Cơ khí');
  const finished=(i,d)=>i>=100&&i<=106||i>=113&&i<=119?1.3:i===109||i===110||i===120||i===121?1.0:.9;
  const drills=pads.map(([x,y,d],i)=>[x,y,finished(i,d)]);
  roundBoard(base,142,88,[...drills,...data.mounts],1.6,paint(0xb88e4d,.04,.68));
  const img=new Image();img.src='data:image/png;base64,'+data.copper;await img.decode();
  const c=document.createElement('canvas');c.width=img.width;c.height=img.height;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);
  const pix=ctx.getImageData(0,0,c.width,c.height);
  for(let i=0;i<pix.data.length;i+=4){const v=pix.data[i];pix.data[i]=194;pix.data[i+1]=113;pix.data[i+2]=58;pix.data[i+3]=255-v;}
  ctx.putImageData(pix,0,0);ctx.globalCompositeOperation='destination-out';
  for(const [x,y,d] of [...drills,...data.mounts]){
    ctx.beginPath();ctx.arc(x*c.width/142,y*c.height/88,d*c.width/284,0,Math.PI*2);ctx.fill();
  }
  sheet(base,new T.MeshStandardMaterial({map:canvasTexture(c),transparent:true,alphaTest:.48,metalness:.38,roughness:.44}),0,0,142,88,-1.632,true);

  const caps=new Set([103,116]); // Unused middle pad on each three-hole fuse footprint.
  const solder=part('SOUDURE','Mối hàn mặt đồng','Hai lỗ giữa F1/F2 để trống khi lắp đế cầu chì ống. Hình dáng mối hàn minh họa.','Cơ khí');
  const fillet=paint(0xbec1b6,.65,.35), blobs=[];
  pads.forEach(([x,y,d],i)=>{
    if(caps.has(i))return;
    const r=d>.99?1.22:.83;
    const profile=[[.24,-2.75],[.3,-2.53],[r*.55,-1.99],[r,-1.72],[r,-1.64]];
    const g=new T.LatheGeometry(profile.map(p=>new T.Vector2(...p)),12);
    g.translate(x,0,y);blobs.push(g);
  });
  mesh(solder,mergeGeometries(blobs),fillet);
  const labels=part('REP','Chú thích lắp ráp','Ký hiệu hỗ trợ đọc vị trí trên mặt linh kiện. Có thể ẩn lớp này để xem mặt phíp trần.','Cơ khí');
  labelPlate(labels,0,0,142,88,.035,g=>{
    g.fillStyle=cssColor;g.textBaseline='middle';
    function txt(v,x,y,size=1.55){g.font='bold '+size+'px Arial';g.fillText(v,x,y);}
    for(const [v,x,y] of [
      ['J4',41.9,23.6],['J3',77.3,23.6],['BTS7960',21.4,34.2],['JP_EN',9.5,37.7],['JP_BTS_V',15.5,23.3],
      ['IR1',14,56.5],['BT1',15.5,75],['R1',8.5,63.4],['R2',34.7,47.6],['R3',4,39.7],['F2   LOGIC',101,6.7],
      ['F1   SERVO',101,49.9],['D2',107.1,18.3],['D1',117.7,35.1],['JP_5V',88.4,17.9],['C3',90,33.8],['C1',116,65.1],
      ['C4',108.3,32.2],['C2',134,56.7],['C5',109,72],['SERVO 1',84.2,39.9],['SERVO 2',84.2,54],
      ['IR3',88.4,62.8],['IR2',88.4,69.1],['5V_SRV',100,57],['GND',114,80.2],
      ['ESP',128,8],['SERVO',127,34],['+',136.2,13.5],['−',136.2,18.6],['−',136.2,40],['+',136.2,45],
      ['JMP4',13.8,10],['JMP2',55,6.3],['JMP3',81.6,19.3],['JMP1',58.4,41.4]])txt(v,x,y);
    txt('PBL5  /  RECEIVER V2',11,81.2,2.2);
  });
  for(const [id,kind,ix,theta,title,info] of [
    ['J1','socket',56,0,'Socket ESP32 · dãy VIN','19 chân, bước 2,54 mm. VIN phía USB; 3V3 phía ăng-ten.'],
    ['J2','socket',18,0,'Socket ESP32 · dãy GND','19 chân, cách tâm J1 đúng 25,40 mm.'],
    ['J3','h1x19',75,0,'Hàng mở rộng J3','19 chân đưa từ J1 ra ngoài.'],['J4','h1x19',37,0,'Hàng mở rộng J4','19 chân đưa từ J2 ra ngoài.'],
    ['BTS7960','h2x4',83,0,'Giắc điều khiển BTS7960','2 × 4 chân. RPWM nối GPIO18, LPWM nối GND. Driver công suất nối ngoài bo.'],
    ['JP_BTS_V','h1x3',86,0,'Chọn nguồn logic BTS','5 V / VCC / 3V3 từ phía USB xuống. Chọn theo module thật.'],
    ['JP_EN','h1x2',88,0,'Cho phép chạy motor','Hai chân nối VCC driver và mạng EN; rút nắp để ngắt EN.'],
    ['JP_5V','h1x2',108,0,'Ngắt nguồn ngoài của ESP32','Tách VIN khỏi buck logic khi rút nắp.'],
    ['IR1','h1x3',93,-90,'Cảm biến IR1','Từ trái sang phải: 3V3 / GND / GPIO19. Module IR nối ngoài.'],
    ['BT1','h1x2',99,0,'Đầu nối nút nhấn','Hai lỗ bước 2,54 mm: GPIO23 / GND từ phía USB xuống. Minh họa đầu cắm nút ngoài.'],
    ['SERVO1','h1x3',124,-90,'Giắc servo 1','Từ trái sang phải: GPIO22 / +5 V servo / GND.'],
    ['SERVO2','h1x3',127,-90,'Giắc servo 2','Từ trái sang phải: GPIO25 / +5 V servo / GND.'],
    ['5V_SRV','h1x4',130,-90,'Hàng chia nguồn servo','Bốn chân cùng nối nhánh +5 V servo.'],
    ['IR3','h1x3',136,-90,'Cảm biến IR3','Từ trái sang phải: GPIO33 / GND / 3V3.'],
    ['IR2','h1x3',139,-90,'Cảm biến IR2','Từ trái sang phải: GPIO32 / GND / 3V3.'],
    ['GND_CHUNG','h1x4',142,-90,'Hàng mass chung','Bốn chân cùng nối GND.']
  ]){
    const group=part(id,title,info,'Đầu nối');cad(group,kind,...pads[ix].slice(0,2),0,theta);
  }
  const shunts=part('SHUNTS','Ba nắp jumper 2,54 mm','Mỗi nắp gài một chân và xoay ngang hàng chân. Cả JP_5V, JP_EN và JP_BTS_V đều đang hở. Có thể ẩn nắp để thấy thanh chân bên dưới.','Đầu nối');
  const jumperPlastic=paint(0x713c2b,.01,.42);
  for(const index of [86,88,108]){
    const [x,y]=pads[index],mid=x-1.27;
    for(const side of [-1,1]){
      box(shunts,jumperPlastic,mid,y+side*.95,7.9,5,.4,5.9);
      box(shunts,jumperPlastic,mid+side*2.32,y,7.9,.37,1.65,5.9);
    }
    box(shunts,jumperPlastic,mid,y,10.4,.9,1.75,.95);
    for(const xx of [x,x-2.54])box(shunts,brass,xx,y,9,.88,.61,.55);
  }
  for(const [id,i,j,kind,span,title,detail] of [
    ['R1',96,97,'res',10.16,'10 kΩ · kéo lên nút','GPIO23 lên 3V3.'],['R2',92,91,'res',10.16,'10 kΩ · kéo xuống PWM','GPIO18 xuống GND.'],['R3',89,90,'res',10.16,'10 kΩ · kéo xuống EN','Mạng EN xuống GND.'],
    ['D1',118,119,'diode',12.7,'1N5408 · nhánh servo','Vạch cathode ở bên trái, nối rail dương sau F1.'],['D2',105,106,'diode',12.7,'1N5408 · nhánh logic','Vạch cathode ở bên trái, nối rail dương sau F2.'],
    ['C1',120,121,'bigcap',5,'1.000 µF · lọc servo','Thân mẫu Ø12,5 mm. Chân dương ở phía USB.'],
    ['C3',109,110,'cap',5,'470 µF · lọc logic','Thân mẫu Ø10 mm. Chân dương ở phía USB.'],
    ['C2',122,123,'disc',5,'100 nF · nhánh servo','Tụ gốm 104, không phân cực.'],['C4',111,112,'disc',5,'100 nF · nhánh logic','Tụ gốm 104, không phân cực.'],['C5',141,140,'disc',5,'100 nF · đường 3V3','Tụ gốm 104, không phân cực.']
  ]){
    const group=part(id,title,detail,'Linh kiện');between(group,kind,i,j,span);
    if(kind==='res'){
      const [x,y]=pads[i],[xx,yy]=pads[j];const ux=(xx-x)/span,uy=(yy-y)/span;
      for(const [d,r,color] of [[2.83,1.265,0x61311e],[4.08,1.15,0x1a1b1a],[5.40,1.15,0xce651e],[7.16,1.26,0xaf923c]]){
        tube(group,paint(color),[x+ux*d,y+uy*d,1.25],[x+ux*(d+.43),y+uy*(d+.43),1.25],r,28);
      }
    }
  }
  for(const [ref,i,j,caption] of [['F1',117,115,'nhánh servo'],['F2',104,102,'nhánh logic']]){
    const group=part(ref,'Cầu chì 5 × 20 · '+caption,'Minh họa đế hở để nhìn ống chì. Chân đế mẫu PTF78 bước 22,60 mm, V2 chừa 22,86 mm. Hai chân ngoài dùng cho đế ống. Ướm đế thật trước khi khoan.','Nguồn');
    between(group,'fuse',i,j,22.6);
    const x=(pads[i][0]+pads[j][0])/2,y=pads[i][1],h=6.1;
    box(group,black,x,y,1.5,24.2,8.5,2.7);
    for(const sign of [-1,1]){
      const xx=x+sign*8.3;
      box(group,metal,xx,y,2.93,3.5,4.2,.5);
      for(const side of [-1,1]){
        const clip=box(group,metal,xx,y+side*2.48,4.93,3.3,.48,4.2);clip.rotation.x=side*.09;
        tube(group,metal,[xx-1.65,y+side*2.52,6.92],[xx+1.65,y+side*2.52,6.92],.34,12);
      }
    }
    const glass=new T.MeshStandardMaterial({color:0x96c4c6,transparent:true,opacity:.42,metalness:.14,roughness:.13,depthWrite:false});
    tube(group,glass,[x-6,y,h],[x+6,y,h],2.45,32);
    for(const sign of [-1,1])tube(group,metal,[x+sign*5.7,y,h],[x+sign*10,y,h],2.5,32);
    tube(group,brass,[x-7,y,h],[x+7,y,h],.17,10);
  }
  function screw(group,x,y,h,r){
    disc(group,metal,x,y,h,r,1.25,24);
    const slot=box(group,ink,x,y,h+.64,r*1.55,.37,.09);slot.rotation.y=-.65;
  }
  for(const [ref,ix,title,detail] of [['DOM_ESP',100,'Domino buck logic','Nhìn từ mặt linh kiện, phía USB là +5 V; chân dưới là GND.'],
                                     ['DOM_SRV',114,'Domino buck servo','Nhìn từ mặt linh kiện, phía USB là GND; chân dưới là +5 V.']]){
    const group=part(ref,title,detail,'Nguồn');const [x,y]=pads[ix];
    const profile=new T.Shape();profile.moveTo(-3.87,0);profile.lineTo(3.94,0);
    profile.lineTo(3.94,6.1);profile.lineTo(2.30,8.95);profile.lineTo(1.75,9.58);
    profile.lineTo(-3.87,9.58);profile.closePath();
    const housing=new T.ExtrudeGeometry(profile,{depth:10.16,bevelEnabled:false});
    mesh(group,housing,blue,x,y-2.54,0);
    for(const yy of [y,y+5.08]){
      box(group,metal,x,yy,-1.4,.85,.85,3);
      disc(group,ink,x-.75,yy,9.61,1.71,.13);
      screw(group,x-.75,yy,9.59,1.42);
      box(group,ink,x+3.94,yy,4,.13,3.6,3.65);box(group,metal,x+4.02,yy,3.15,.12,2.7,.44);
    }
    box(group,paint(0x225c80),x-.2,y+2.54,9.59,5.75,.10,.05);
  }
  for(let n=0;n<4;n++){
    const group=part('JMP'+(n+1),['Cầu GND','Cầu GPIO22 phía ESP32','Cầu GPIO22 phía servo','Cầu VIN'][n],'Dây cầu mặt trên nối đúng hai lỗ đỏ cùng số trên trang 4.','Cầu dây');
    const [a,b]=[pads[146+2*n],pads[147+2*n]].map(p=>p.slice(0,2));const r=.32;
    for(const p of [a,b])tube(group,metal,[...p,-2.55],[...p,.72],r,12);
    tube(group,metal,[...a,.72],[...b,.72],r,14);
  }
  for(let i=0;i<4;i++){
    const [x,y]=data.mounts[i];const g=part('M3_'+(i+1),'Trụ và vít M3','Lỗ Ø3,2 mm. Minh họa trụ lục giác cao 6 mm.','Cơ khí');
    disc(g,brass,x,y,-4.65,2.85,6,6);disc(g,metal,x,y,.17,3.05,.34);
    screw(g,x,y,.83,2.42);disc(g,metal,x,y,-1.5,1.4,3.1);
  }
  const esp=part('ESP32','ESP32 DevKit 38 chân','Hai hàng 19 chân, pitch 2,54 mm và cách nhau 25,40 mm. Thân DevKitC V4 tham chiếu 27,94 × 48,26 mm. USB hướng lên trang 4, ăng-ten hướng xuống.','Bộ điều khiển');
  const x=61,y=49.14,h=10.75;
  box(esp,boardGreen,x,y,h,27.94,48.26,1.55);
  for(const xx of [48.3,73.7]){
    box(esp,black,xx,y,h-2,2.52,48.1,2.5);
    for(let n=0;n<19;n++){
      const yy=26.28+n*2.54;
      box(esp,metal,xx,yy,7.6,.62,.62,8.8);disc(esp,metal,xx,yy,h+.83,.8,.16,12);
    }
  }
  cad(esp,'radio',x,63.7,h+.78,180);
  labelPlate(esp,x-7,58.8,14,8,h+3.94,g=>{
    g.fillStyle='#303b3a';g.font='bold 1.45px Arial';g.fillText('ESPRESSIF',1,2.4);
    g.font='1.15px Arial';g.fillText('ESP-WROOM-32',1,4.7);
    g.font='.9px Arial';g.fillText('Wi-Fi  /  Bluetooth',1,6.4);
  });
  const z=h+.8;
  // USB shell, recessed opening and tongue face the short edge of the DevKit.
  box(esp,metal,x,26.3,z+1.45,7.8,5.55,2.9);
  box(esp,ink,x,23.49,z+1.4,6.7,.12,1.95);
  box(esp,black,x,23.34,z+1,4.75,.27,.54);
  for(const xx of [52,70]){
    box(esp,metal,xx,28.1,z+.66,3.4,4.25,1.3);
    disc(esp,ink,xx,28.1,z+1.6,1.22,.97);
  }
  function ic(xx,yy,w,d,count){
    box(esp,ink,xx,yy,z+.68,w,d,1.16);
    for(const sign of [-1,1])for(let n=0;n<count;n++){
      const p=(n+.5)/count-.5;
      box(esp,metal,xx+sign*(w/2+.13),yy+p*d,z+.26,.5,.22,.21);
      box(esp,metal,xx+p*w,yy+sign*(d/2+.12),z+.26,.22,.5,.21);
    }
  }
  ic(60.1,38.2,4.8,4.8,7);
  box(esp,metal,67.9,37.5,z+.3,4,4.6,.5);box(esp,ink,67.9,36.4,z+.95,4.4,3.5,1.5);
  for(let i=0;i<3;i++)box(esp,metal,66.45+i*1.45,33.8,z+.25,.65,2.1,.4);
  for(const [xx,yy] of [[54,34],[53,36.4],[54.3,40],[55,46],[58,44],[60,47],[64,46],[67,44],[65.2,40.5],[55,50.5],[64,49.8],[52.5,44.7],[68.4,47.7],[56.5,32.5]]){
    box(esp,metal,xx,yy,z+.27,1.8,.84,.42);box(esp,paint(0xae9676),xx,yy,z+.42,1.04,.86,.42);
  }
  labelPlate(esp,47.03,25.01,27.94,48.26,z+.03,g=>{
    g.fillStyle='#e1debf';g.font='.84px Arial';g.textBaseline='middle';
    const left='CLK D0 D1 15 2 0 4 16 17 5 18 19 G 21 RX TX 22 23 G'.split(' ');
    const right='5V CMD D3 D2 13 G 12 14 27 26 25 33 32 35 34 VN VP EN 3V3'.split(' ');
    for(let i=0;i<19;i++){g.textAlign='left';g.fillText(left[i],2.3,1.27+i*2.54);g.textAlign='right';g.fillText(right[i],25.64,1.27+i*2.54);}
    g.textAlign='center';g.font='bold 1px Arial';g.fillText('EN',4.9,7);g.fillText('BOOT',23,7);
  });
  return {pcb,entries};
}
