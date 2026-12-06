import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {createAssembly} from './assembly.js';

async function start(){
  const el=id=>document.getElementById(id),canvas=el('view'),stage=canvas.parentElement;
  const renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true,preserveDrawingBuffer:true});
  renderer.setPixelRatio(Math.min(1.75,window.devicePixelRatio||1));renderer.setClearColor(0,0);
  renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.0;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
  const scene=new T.Scene(),pmrem=new T.PMREMGenerator(renderer),room=new RoomEnvironment();
  const env=pmrem.fromScene(room,.04);scene.environment=env.texture;scene.environmentIntensity=.70;room.dispose();pmrem.dispose();
  scene.add(new T.HemisphereLight(0xfffaef,0x969583,.85));
  const key=new T.DirectionalLight(0xfff1d7,2.35);key.position.set(0,160,-30);key.target.position.set(71,0,44);
  key.castShadow=true;key.shadow.mapSize.set(2048,2048);
  Object.assign(key.shadow.camera,{left:-96,right:96,top:83,bottom:-83,near:1,far:320});key.shadow.normalBias=.065;
  scene.add(key,key.target);
  const data=JSON.parse(el('payload').textContent);
  const {pcb,entries}=await createAssembly(data);scene.add(pcb);
  pcb.traverse(o=>{if(o.isMesh){o.castShadow=!o.material.transparent;o.receiveShadow=true;}});
  const ground=new T.Mesh(new T.PlaneGeometry(1300,1300),new T.ShadowMaterial({color:0x384036,opacity:.18,depthWrite:false}));
  ground.rotation.x=-Math.PI/2;ground.position.set(71,-7.8,44);ground.receiveShadow=true;scene.add(ground);
  const camera=new T.PerspectiveCamera(33,1,1,1800);const orbit=new OrbitControls(camera,canvas);
  orbit.minDistance=35;orbit.maxDistance=450;orbit.enableDamping=false;orbit.enablePan=true;
  function draw(){ground.visible=camera.position.y>0;renderer.render(scene,camera);}
  const presets={iso:[.23,.90,.94],top:[0,1,.00001],bottom:[0,-1,.00001],edge:[.14,.19,1]};
  let preset='iso',automatic=false;
  function setView(view){
    automatic=true;preset=view;
    const aspect=canvas.clientWidth/Math.max(1,canvas.clientHeight);
    const distance=Math.max(180,166/aspect/(2*Math.tan(33*Math.PI/360)))*1.115;
    orbit.target.set(71,3.1,44);camera.up.set(0,1,0);
    camera.position.copy(orbit.target).addScaledVector(new T.Vector3(...presets[view]).normalize(),distance);
    orbit.update();for(const b of document.querySelectorAll('[data-view]'))b.setAttribute('aria-pressed',String(b.dataset.view===view));
    automatic=false;draw();
  }
  orbit.addEventListener('change',draw);
  orbit.addEventListener('start',()=>{if(!automatic){preset=null;document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed','false'));}});
  const resize=()=>{renderer.setSize(stage.clientWidth,stage.clientHeight,false);camera.aspect=stage.clientWidth/stage.clientHeight;camera.updateProjectionMatrix();if(preset)setView(preset);else draw();};
  new ResizeObserver(resize).observe(stage);resize();
  for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>setView(b.dataset.view);
  const marker=new T.Box3Helper(new T.Box3(),0xa34c31);marker.visible=false;scene.add(marker);
  function select(id){
    const obj=entries.get(id),p=obj.userData;el('parts').value=id;el('ref').textContent=id==='PCB'?'V2':id;
    el('name').textContent=p.label;el('info').textContent=p.detail;
    marker.visible=id!=='PCB'&&obj.visible;
    if(marker.visible){marker.box.setFromObject(obj).expandByScalar(.75);}
    draw();
  }
  const categories=new Map();
  for(const [id,obj] of entries){
    if(['PCB','REP','SOUDURE'].includes(id))continue;
    const k=obj.userData.category;if(!categories.has(k)){
      const opt=document.createElement('optgroup');opt.label=k;el('parts').append(opt);categories.set(k,opt);
    }
    const opt=new Option(id+' · '+obj.userData.label,id);categories.get(k).append(opt);
  }
  el('parts').onchange=()=>select(el('parts').value);
  function toggle(input,ids){el(input).onchange=()=>{ids.forEach(id=>entries.get(id).visible=el(input).checked);select(el('parts').value);};}
  toggle('esp',['ESP32']);toggle('wires',['JMP1','JMP2','JMP3','JMP4']);toggle('labels',['REP']);toggle('shunts',['SHUNTS']);
  const ray=new T.Raycaster();let pointer;
  canvas.addEventListener('pointerdown',e=>pointer=[e.clientX,e.clientY]);
  canvas.addEventListener('pointerup',e=>{
    if(!pointer||Math.hypot(e.clientX-pointer[0],e.clientY-pointer[1])>5)return;
    const r=canvas.getBoundingClientRect();ray.setFromCamera(new T.Vector2((e.clientX-r.left)/r.width*2-1,1-(e.clientY-r.top)/r.height*2),camera);
    const allowed=[...entries.values()].filter(o=>o.visible&&!['REP','SOUDURE'].includes(o.name));
    const hit=ray.intersectObjects(allowed,true)[0];if(!hit)return;
    let o=hit.object;while(o&&!entries.has(o.name))o=o.parent;if(o)select(o.name);
  });
  select('PCB');setView('iso');el('error').hidden=true;
  window.modelV2={
    refs:[...entries.keys()],setView,select,
    visible:id=>entries.get(id).visible,
    camera:()=>camera.position.toArray(),
    async glb(){
      const exportRoot=pcb.clone(true);
      exportRoot.scale.setScalar(.001);
      exportRoot.traverse(o=>o.visible=true);
      exportRoot.userData={source:'esp32_pcb_v2_in_thu_cong_1ti1_A4.pdf',sha256:data.sourceHash,boardMm:[142,88,1.6],drilledPads:154,mountingHoles:4,componentMeshes:'KiCad packages3D / CC BY-SA with design exception; see credits in viewer'};
      const out=await new GLTFExporter().parseAsync(exportRoot,{binary:true,onlyVisible:true});
      const bytes=new Uint8Array(out);const chunks=[];
      for(let i=0;i<bytes.length;i+=24576)chunks.push(btoa(String.fromCharCode(...bytes.subarray(i,i+24576))));
      return chunks.join('');
    }
  };
}
start().catch(e=>{console.error(e);document.getElementById('error').textContent='Trình duyệt chưa mở được 3D. Mở bằng Chrome hoặc Edge có WebGL, hoặc dùng tệp GLB đi kèm.';});
