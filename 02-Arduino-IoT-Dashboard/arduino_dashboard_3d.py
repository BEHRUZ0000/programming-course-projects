import json
import os
import threading
import time
from flask import Flask, jsonify, render_template_string
import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv('MQTT_HOST', '127.0.0.1')
MQTT_PORT = int(os.getenv('MQTT_PORT', '1883'))
WEB_HOST = os.getenv('WEB_HOST', '127.0.0.1')
WEB_PORT = int(os.getenv('WEB_PORT', '5000'))

app = Flask(__name__)
lock = threading.Lock()
state = {
    'connected': False,
    'sensors': {
        'movement': {'data': {}, 'updated': None},
        'thermo': {'data': {}, 'updated': None},
        'distance': {'data': {}, 'updated': None},
        'knob': {'data': {}, 'updated': None},
        'buttons': {'data': {}, 'updated': None},
    }
}

HTML = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Arduino · Live Sensor Dashboard</title>
<style>
:root{color-scheme:dark;--bg:#0b1220;--panel:#152238;--border:#2b405d;--muted:#9fb2ca;--ink:#edf5ff;--cyan:#46d7e7;--green:#56e6a5;--orange:#ffb86b}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 15% 0%,#193153,var(--bg) 52%);color:var(--ink);font:16px system-ui,-apple-system,Segoe UI,sans-serif;min-height:100vh}
main{max-width:1200px;margin:auto;padding:26px 20px 40px}.top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:24px}
h1{margin:0;font-size:clamp(24px,3vw,34px);letter-spacing:-.8px}header p{margin:6px 0 0;color:var(--muted)}.status{display:flex;align-items:center;gap:9px;background:#19283c;border:1px solid var(--border);border-radius:100px;padding:10px 15px;font-size:14px}
.dot{height:10px;width:10px;background:#f3a45b;border-radius:50%}.dot.online{background:var(--green);box-shadow:0 0 12px var(--green)}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.movement-card{grid-column:1/-1;min-height:320px}.movement-layout{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(180px,1fr);gap:20px;align-items:center}.plane-viewport{position:relative;min-height:270px;height:310px;border:1px solid #35516c;border-radius:16px;overflow:hidden;background:radial-gradient(circle at 50% 45%,#233d5c,#0b1728)}.plane-viewport canvas{display:block;width:100%;height:100%}.plane-hint{position:absolute;bottom:10px;left:12px;font-size:12px;color:#b4c8dc;pointer-events:none}.motion-values{display:grid;gap:12px}.motion-metric{background:#20344a;border:1px solid #36506a;border-radius:12px;padding:12px;display:flex;align-items:center;justify-content:space-between;gap:12px}.motion-metric strong{font-size:23px;font-variant-numeric:tabular-nums}.reset-btn{background:#274a67;color:#e9f6ff;border:1px solid #527e9c;border-radius:10px;padding:10px 14px;cursor:pointer}.reset-btn:hover{background:#35668a}.plane-error{font-size:13px;color:#ffb86b}.card{background:linear-gradient(155deg,#1a2b43,#121f33);border:1px solid var(--border);border-radius:20px;padding:22px;min-height:280px;box-shadow:0 12px 35px #0002}
.card h2{font-size:19px;margin:0 0 4px}.sub{color:var(--muted);font-size:13px;margin:0 0 18px}.gauges{display:flex;justify-content:space-around;align-items:center;gap:12px;flex-wrap:wrap}
.gauge{position:relative;width:155px;height:155px;border-radius:50%;background:conic-gradient(var(--cyan) 0deg, #2a3b51 0deg);display:grid;place-items:center;transition:background .35s}
.gauge.humidity{background:conic-gradient(var(--green) 0deg,#2a3b51 0deg)}.gauge:before{content:"";position:absolute;inset:13px;background:#152238;border-radius:50%}
.gauge-content{z-index:1;text-align:center}.value{font-size:31px;font-weight:750;letter-spacing:-1px}.unit{font-size:14px;color:var(--muted)}.glabel{text-align:center;margin-top:12px;color:var(--muted);font-size:14px}
.knob-wrap{display:flex;align-items:center;justify-content:space-around;gap:20px;flex-wrap:wrap;margin-top:15px}.knob{width:185px;height:185px;border-radius:50%;background:repeating-conic-gradient(#405773 0deg 2deg,#233650 2deg 10deg);display:grid;place-items:center;box-shadow:0 10px 22px #0005}
.knob-face{height:150px;width:150px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#526b86,#1c2c43 65%);border:5px solid #69819b;position:relative;box-shadow:inset 0 0 15px #0008}
.needle{position:absolute;left:50%;top:12px;transform:translateX(-50%);height:47px;width:7px;border-radius:6px;background:var(--cyan);box-shadow:0 0 10px #46d7e766;transform-origin:50% 63px;transition:transform .2s}
.knob-details{text-align:center}.knob-number{font-size:45px;font-weight:750}.pressed{display:inline-block;margin-top:12px;padding:7px 14px;border:1px solid #52637c;border-radius:99px;color:var(--muted)}.pressed.active{background:#1b6c52;color:#baffdd;border-color:var(--green)}
.buttons{display:flex;justify-content:space-around;align-items:center;gap:12px;min-height:180px}.button-outer{text-align:center}.button-led{width:94px;height:94px;display:grid;place-items:center;border-radius:20px;background:linear-gradient(150deg,#354962,#1c2b40);border:2px solid #4c6583;box-shadow:0 9px 0 #0a1320,0 13px 18px #0006;font-size:32px;font-weight:750;transition:all .12s}.button-led.active{transform:translateY(7px);background:linear-gradient(150deg,#7df5bf,#1da57c);color:#062c23;border-color:#afffda;box-shadow:0 2px 0 #0a1320,0 0 28px #4ae4a855}.button-label{font-size:12px;color:var(--muted);margin-top:18px}
.ruler-container{margin-top:32px}.ruler{height:110px;position:relative;border:1px solid #45617e;border-radius:12px;background:linear-gradient(180deg,#20344c,#16263b);overflow:hidden}.ticks{position:absolute;inset:0;display:flex;justify-content:space-between;padding:12px 13px 8px}.tick{width:1px;height:25px;background:#7894b1;position:relative}.tick.major{height:42px;background:#a5c0db}.tick span{position:absolute;top:47px;left:50%;transform:translateX(-50%);font-size:12px;color:var(--muted)}.marker{position:absolute;top:0;bottom:0;left:0;width:3px;background:var(--orange);box-shadow:0 0 15px var(--orange);transition:left .25s}.marker:before{content:"";position:absolute;top:0;left:-7px;border-left:9px solid transparent;border-right:9px solid transparent;border-top:12px solid var(--orange)}
.distance-reading{text-align:center;margin-top:16px;font-size:33px;font-weight:750}.foot{color:var(--muted);font-size:13px;margin-top:18px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}.age{font-size:12px;color:var(--muted);margin-top:14px}.stale{color:var(--orange)}
@media(max-width:750px){.movement-layout{grid-template-columns:1fr}.plane-viewport{height:260px;min-height:260px}.motion-values{grid-template-columns:repeat(3,minmax(0,1fr))}.motion-metric{flex-direction:column;align-items:start}.motion-metric strong{font-size:19px}.reset-btn{grid-column:1/-1}.grid{grid-template-columns:1fr}.card{padding:18px}.gauge{width:140px;height:140px}.button-led{width:78px;height:78px}.knob{width:165px;height:165px}.knob-face{width:133px;height:133px}}
@media(max-width:420px){.motion-values{grid-template-columns:1fr 1fr}.gauges{gap:8px}.gauge{width:122px;height:122px}.button-led{width:68px;height:68px}}
</style></head><body><main>
<header class="top"><div><h1>Arduino Sensor Dashboard</h1><p>Live MQTT telemetry</p></div><div class="status"><span id="dot" class="dot"></span><span id="connection">Connecting…</span></div></header>
<section class="grid">
<article class="card movement-card"><h2>Movement · 3D aircraft</h2><p class="sub">Live gyroscope rotation · Arduino Modulino Movement</p>
<div class="movement-layout"><div class="plane-viewport" id="planeViewport"><div class="plane-hint">Gyroscope integration · relative attitude</div></div>
<div class="motion-values"><div class="motion-metric"><span>Roll rate</span><strong id="rollRate">—</strong></div><div class="motion-metric"><span>Pitch rate</span><strong id="pitchRate">—</strong></div><div class="motion-metric"><span>Yaw rate</span><strong id="yawRate">—</strong></div><button type="button" class="reset-btn" id="resetPlane">Reset orientation</button><div class="plane-error" id="planeError"></div></div></div><div class="age" id="movementAge">Awaiting data</div></article>
<article class="card"><h2>Thermo</h2><p class="sub">Temperature and relative humidity</p><div class="gauges">
<div><div id="tempGauge" class="gauge"><div class="gauge-content"><div class="value"><span id="temperature">—</span><span class="unit"> °C</span></div></div></div><div class="glabel">Temperature</div></div>
<div><div id="humidityGauge" class="gauge humidity"><div class="gauge-content"><div class="value"><span id="humidity">—</span><span class="unit"> %</span></div></div></div><div class="glabel">Humidity</div></div>
</div><div class="age" id="thermoAge">Awaiting data</div></article>
<article class="card"><h2>Knob</h2><p class="sub">Rotary encoder and push-button</p><div class="knob-wrap"><div class="knob"><div class="knob-face"><div class="needle" id="needle"></div></div></div><div class="knob-details"><div class="knob-number" id="knobValue">—</div><div class="unit">Encoder count</div><div class="pressed" id="knobPressed">Not pressed</div></div></div><div class="age" id="knobAge">Awaiting data</div></article>
<article class="card"><h2>Buttons</h2><p class="sub">Live state of three physical Modulino buttons</p><div class="buttons"><div class="button-outer"><div class="button-led" id="btnA">A</div><div class="button-label" id="btnAState">Released</div></div><div class="button-outer"><div class="button-led" id="btnB">B</div><div class="button-label" id="btnBState">Released</div></div><div class="button-outer"><div class="button-led" id="btnC">C</div><div class="button-label" id="btnCState">Released</div></div></div><div class="age" id="buttonsAge">Awaiting data</div></article>
<article class="card"><h2>Distance</h2><p class="sub">Measured range · ruler scale 0–1000 mm</p><div class="ruler-container"><div class="ruler" id="ruler"><div class="ticks" id="ticks"></div><div class="marker" id="marker" style="display:none"></div></div><div class="distance-reading"><span id="distance">—</span> <span class="unit">mm</span></div></div><div class="age" id="distanceAge">Awaiting data</div></article>
</section><div class="foot"><span>Broker: <span id="broker">—</span></span><span>Topics: arduino/movement · arduino/thermo · arduino/knob · arduino/buttons · arduino/distance</span></div>
</main><script>
const $=id=>document.getElementById(id);const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
for(let i=0;i<=20;i++){const t=document.createElement('div');t.className='tick'+(i%2===0?' major':'');if(i%2===0){const s=document.createElement('span');s.textContent=i*50;t.appendChild(s)}$('ticks').appendChild(t)}
function gauge(id,value,min,max,color){const pct=clamp((value-min)/(max-min),0,1);$(id).style.background=`conic-gradient(${color} 0deg ${pct*360}deg,#2a3b51 ${pct*360}deg 360deg)`}
function age(id,updated){const el=$(id);if(!updated){el.textContent='Awaiting data';el.classList.add('stale');return}const sec=Math.floor(Date.now()/1000-updated);el.textContent=sec>5?`Last reading ${sec}s ago · stale`:`Updated ${sec}s ago`;el.classList.toggle('stale',sec>5)}
function updateSensor(name,item){const d=item.data||{};age(name+'Age',item.updated);
if(name==='movement'){if(window.updateMovement)window.updateMovement(d,item.updated);
}else if(name==='thermo'){
 const t=Number(d.temperature),h=Number(d.humidity);
 if(Number.isFinite(t)&&d.temperature!=null){$('temperature').textContent=t.toFixed(1);gauge('tempGauge',t,-10,50,'#46d7e7')}
 if(Number.isFinite(h)&&d.humidity!=null){$('humidity').textContent=h.toFixed(1);gauge('humidityGauge',h,0,100,'#56e6a5')}
}else if(name==='knob'){
 const v=Number(d.value);if(Number.isFinite(v)&&d.value!=null){$('knobValue').textContent=v;$('needle').style.transform=`translateX(-50%) rotate(${((v%24)+24)%24*15}deg)`}
 const p=d.pressed===true;$('knobPressed').classList.toggle('active',p);$('knobPressed').textContent=p?'Pressed':'Not pressed';
}else if(name==='buttons'){
 for(const k of ['A','B','C']){const p=d[k]===true;$('btn'+k).classList.toggle('active',p);$('btn'+k+'State').textContent=p?'Pressed':'Released'}
}else if(name==='distance'){
 const v=Number(d.distance_mm);if(Number.isFinite(v)&&d.distance_mm!=null){$('distance').textContent=v.toFixed(1);$('marker').style.display='block';$('marker').style.left=`calc(${clamp(v/1000,0,1)*100}% - 1px)`}
}}
async function refresh(){try{const r=await fetch('/api/sensors',{cache:'no-store'});if(!r.ok)throw Error(r.status);const s=await r.json();$('dot').classList.toggle('online',s.connected);$('connection').textContent=s.connected?'MQTT connected':'MQTT disconnected';$('broker').textContent=s.broker;for(const [name,item] of Object.entries(s.sensors))updateSensor(name,item)}catch(e){$('dot').classList.remove('online');$('connection').textContent='Dashboard server unavailable'}}
refresh();setInterval(refresh,300);
</script>
<script type="module">
import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.160.1/build/three.module.js';
const viewport=document.getElementById('planeViewport');
const scene=new THREE.Scene();
const camera=new THREE.PerspectiveCamera(38,1,.1,100);
camera.position.set(5,3.2,7.7);camera.lookAt(0,0,0);
const renderer=new THREE.WebGLRenderer({antialias:true,alpha:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));
viewport.prepend(renderer.domElement);
scene.add(new THREE.HemisphereLight(0xc7eaff,0x1c314a,2.2));
const light=new THREE.DirectionalLight(0xffffff,2.5);light.position.set(4,8,6);scene.add(light);
const plane=new THREE.Group();scene.add(plane);
const material=(color,metalness=.12)=>new THREE.MeshStandardMaterial({color,metalness,roughness:.55,side:THREE.DoubleSide});
const body=material(0xe1ebf7),wing=material(0x45c4ee),trim=material(0x123a60),glass=material(0x245b80,.35);
function box(w,h,d,mat,x=0,y=0,z=0){const m=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),mat);m.position.set(x,y,z);plane.add(m);return m;}
// Aircraft points along negative Z. X = right wing, Y = up.
box(.48,.43,3.5,body,0,0,0);
const nose=new THREE.Mesh(new THREE.ConeGeometry(.31,.8,24),trim);nose.rotation.x=-Math.PI/2;nose.position.z=-2.08;plane.add(nose);
box(4.6,.09,.83,wing,0,0,-.3);
box(1.75,.08,.52,wing,0,.10,1.32);
box(.10,.83,.6,wing,0,.45,1.38);
box(.4,.19,.85,glass,0,.27,-.75);
for(const x of [-1.7,1.7])box(.1,.11,.6,trim,x,-.04,-.28);
const grid=new THREE.GridHelper(9,18,0x41627e,0x24435b);grid.position.y=-1.65;scene.add(grid);
const rollAxis=new THREE.Vector3(0,0,-1),pitchAxis=new THREE.Vector3(1,0,0),yawAxis=new THREE.Vector3(0,1,0);
let prevSample=null;
window.updateMovement=(d,updated)=>{
  for(const [key,id] of [['roll','rollRate'],['pitch','pitchRate'],['yaw','yawRate']]){
    const v=Number(d[key]);document.getElementById(id).textContent=d[key]!=null&&Number.isFinite(v)?v.toFixed(1)+' °/s':'—';
  }
  if(!updated||updated===prevSample)return;
  const dt=prevSample==null?0:Math.max(0,Math.min(updated-prevSample,.2));
  prevSample=updated;
  // The Arduino sketch sends gyro angular velocity, not absolute angles.
  // Integrate the rates around the airplane's local axes.
  const roll=Number(d.roll),pitch=Number(d.pitch),yaw=Number(d.yaw);
  if(![roll,pitch,yaw].every(Number.isFinite))return;
  const deg=Math.PI/180;
  plane.rotateOnAxis(rollAxis,roll*deg*dt);
  plane.rotateOnAxis(pitchAxis,pitch*deg*dt);
  plane.rotateOnAxis(yawAxis,yaw*deg*dt);
};
document.getElementById('resetPlane').addEventListener('click',()=>{plane.quaternion.identity();});
function resize(){const w=viewport.clientWidth,h=viewport.clientHeight;camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h,false);}
new ResizeObserver(resize).observe(viewport);resize();
function animate(){requestAnimationFrame(animate);renderer.render(scene,camera);}animate();
</script></body></html>'''

@app.get('/')
def home():
    return render_template_string(HTML)

@app.get('/api/sensors')
def sensors():
    with lock:
        snapshot = json.loads(json.dumps(state))
    snapshot['broker'] = f'{MQTT_HOST}:{MQTT_PORT}'
    return jsonify(snapshot)

def on_connect(client, userdata, flags, reason_code, properties):
    ok = not reason_code.is_failure
    with lock:
        state['connected'] = ok
    if ok:
        client.subscribe('arduino/movement')
        client.subscribe('arduino/thermo')
        client.subscribe('arduino/distance')
        client.subscribe('arduino/knob')
        client.subscribe('arduino/buttons')
        print('MQTT connected; subscribed to five sensor topics')
    else:
        print('MQTT connection failed:', reason_code)

def on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    with lock:
        state['connected'] = False
    print('MQTT disconnected:', reason_code)

def on_message(client, userdata, message):
    name = message.topic.rsplit('/', 1)[-1]
    if name not in state['sensors']:
        return
    try:
        payload = json.loads(message.payload.decode('utf-8'))
        if not isinstance(payload, dict):
            return
    except (ValueError, UnicodeDecodeError):
        print('Ignoring malformed JSON on', message.topic)
        return
    with lock:
        state['sensors'][name] = {'data': payload, 'updated': time.time()}

def start_mqtt():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_start()
    return client

if __name__ == '__main__':
    start_mqtt()
    print(f'Open http://localhost:{WEB_PORT}')
    app.run(host=WEB_HOST, port=WEB_PORT, debug=False, threaded=True)
