// Una sola fuente y escala de colores para mapa, visualizador y video.
import { instalarMapaBase } from "./mapa_base.js";
const ESTADOS = [
  ["rapida", "Vía rápida", "#22c55e"], ["normal", "Tráfico normal", "#eab308"],
  ["saturada", "Saturada", "#ef4444"], ["cerrada", "Cerrada", "#b6c1cf"],
  ["sin_datos", "Sin datos", "#475569"], ["insuficiente", "Pocas muestras", "#64748b"]
];
const fmt = new Intl.NumberFormat("es-PE", {maximumFractionDigits: 1});
export const estado = q => q === 255 ? 4 : q === 254 ? 5 : q === 0 ? 3 : q < 50 ? 2 : q < 75 ? 1 : 0;
const enc = s => String(s ?? "").replace(/[&<>"']/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]));
const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const num = x => fmt.format(x);
const hh = h => String(h).padStart(2,"0")+":00";
const today = () => new Intl.DateTimeFormat("en-CA",{timeZone:"America/Lima",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
const wait = ms => new Promise(r=>setTimeout(r,ms));
const KEY = "puno.trafico.beta03";
function prefs(){try {return JSON.parse(localStorage.getItem(KEY))||{};}catch{return {};}}
function save(x){try{localStorage.setItem(KEY,JSON.stringify(x));}catch{}}
const initial = {fuente:"candelaria",desde:"2026-02-05",hasta:"2026-02-11",fecha:"2026-02-09",hora:12};
const callesClave=["simón bolívar","el sol","costanera","la torre","floral","sesquicentenario"];
function rotulos(d){
  return callesClave.map(n=>d.aristas.filter(e=>e.nombre.toLowerCase().includes(n)).sort((a,b)=>b.longitud_m-a.longitud_m)[0]).filter(Boolean);
}

export function interpretar(d) {
  const n=d.aristas.length, matriz=bytes(d.matriz_b64);
  if (!n || matriz.length !== n*d.horas) throw new Error("Dataset incompleto.");
  const vel=d.vel_b64 ? new DataView(bytes(d.vel_b64).buffer):null;
  const muestras=d.muestras_b64 ? new DataView(bytes(d.muestras_b64).buffer):null;
  if ((vel && vel.byteLength!==matriz.length*2)||(muestras&&muestras.byteLength!==matriz.length*2)) throw new Error("Dataset real incompleto.");
  const conteos=Array.from({length:d.horas},()=>Array(6).fill(0));
  for(let k=0;k<matriz.length;k++) conteos[Math.floor(k/n)][estado(matriz[k])]++;
  function lectura(t,i){
    const k=t*n+i,q=matriz[k],m=muestras?muestras.getUint16(k*2,true):null;
    return {q,estado:estado(q),vel:vel?(m||q<=100?vel.getUint16(k*2,true)/10:null):(q<=100?d.aristas[i].vel_libre*q/100:null),m:m===0&&q<=100?null:m};
  }
  return {...d,n,matriz,conteos,lectura};
}

export function etiqueta(d,t){return d.dias[Math.floor(t/24)].fecha+" · "+hh(t%24);}
function resumen(d,t){
  return d.conteos[t].map((n,i)=>({n,p:100*n/d.n,label:ESTADOS[i][1],color:ESTADOS[i][2]}));
}
function graficoHoras(c,d,t,x,y,w,h){
  const dia=Math.floor(t/24)*24, bar=w/24;
  c.fillStyle="#94a3b8"; c.font="12px system-ui";
  for(let a=0;a<24;a++){
    let bottom=y+h;
    for(let k=0;k<6;k++){
      const alto=d.conteos[dia+a][k]/d.n*h;
      c.fillStyle=ESTADOS[k][2]; c.fillRect(x+a*bar+1,bottom-alto,Math.max(1,bar-2),alto);
      bottom-=alto;
    }
    if(a%6===0){c.fillStyle="#94a3b8"; c.fillText(String(a).padStart(2,"0")+"h",x+a*bar,y+h+16);}
  }
  c.strokeStyle="#f8fafc"; c.lineWidth=2; c.strokeRect(x+(t%24)*bar,y,bar,h);
}
function historial(c,d,t,i,w,h){
  c.clearRect(0,0,w,h); const base=Math.floor(t/24)*24, top=12,bottom=h-23;
  const max=Math.max(d.aristas[i].vel_libre, ...Array.from({length:24},(_,j)=>d.lectura(base+j,i).vel||0),1);
  c.strokeStyle="#334155"; c.beginPath(); c.moveTo(30,bottom); c.lineTo(w-8,bottom); c.stroke();
  c.fillStyle="#94a3b8";c.font="11px system-ui";c.fillText(num(max),0,top+5);c.fillText("0",10,bottom);
  for(let j=0;j<24;j++){
    const r=d.lectura(base+j,i);if(r.vel==null)continue;
    const bw=(w-38)/24,alto=(bottom-top)*r.vel/max;
    c.fillStyle=ESTADOS[r.estado][2];c.fillRect(30+j*bw,bottom-alto,Math.max(2,bw-2),alto);
    if(j===t%24){c.strokeStyle="#fff";c.strokeRect(30+j*bw,bottom-alto,Math.max(2,bw-2),Math.max(1,alto));}
  }
  for(let j=0;j<24;j+=6)c.fillText(hh(j),30+j*(w-38)/24,h-5);
}

// Imagen del video: geometría geográfica del dataset, sin grabar tiles ajenos.
// Las coordenadas se proyectan respetando la escala de latitud/longitud local.
export function renderFotograma(canvas,d,t){
  const c=canvas.getContext("2d"),W=canvas.width,H=canvas.height;
  const sx=W/1280,sy=H/720;c.save();c.scale(sx,sy);
  c.fillStyle="#0b1421";c.fillRect(0,0,1280,720);
  c.fillStyle="#e2e8f0";c.font="bold 27px system-ui";c.fillText("Puno en Movimiento",32,43);
  const fuenteVideo=d.fuente==="real"?"Observaciones reales":d.fuente==="candelaria"?"CANDELARIA 2026 · SIMULACIÓN":("ARCHIVO · "+(d.origen==="simulado"?"SIMULADO":d.origen==="real"&&d.origen_verificado?"DATOS REALES GUARDADOS":"ORIGEN DECLARADO / NO VERIFICADO"));
  c.fillStyle="#9aaec2";c.font="16px system-ui";c.fillText(fuenteVideo,32,70);
  c.fillStyle="#f8fafc";c.font="bold 26px system-ui";c.textAlign="right";c.fillText(etiqueta(d,t),1248,44);c.textAlign="left";
  c.fillStyle="#111e2c";c.fillRect(24,94,843,576);c.fillRect(883,94,373,576);
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  for(const e of d.aristas)for(const p of e.coords){minX=Math.min(minX,p[0]);maxX=Math.max(maxX,p[0]);minY=Math.min(minY,p[1]);maxY=Math.max(maxY,p[1]);}
  const cos=Math.cos((minY+maxY)/2*Math.PI/180),scale=Math.min(790/Math.max(.00001,(maxX-minX)*cos),530/Math.max(.00001,maxY-minY));
  const px=p=>445+(p[0]-(minX+maxX)/2)*cos*scale,py=p=>382-(p[1]-(minY+maxY)/2)*scale;
  c.lineJoin="round";c.lineCap="round";
  for(let k of [4,5,0,1,2,3]){
    c.beginPath();c.strokeStyle=ESTADOS[k][2];c.lineWidth=k===2||k===3?2.6:1.6;c.setLineDash(k===3?[4,3]:[]);
    for(let i=0;i<d.n;i++){if(estado(d.matriz[t*d.n+i])!==k)continue;const a=d.aristas[i].coords;c.moveTo(px(a[0]),py(a[0]));for(let j=1;j<a.length;j++)c.lineTo(px(a[j]),py(a[j]));}
    c.stroke();
  }
  c.setLineDash([]);
  c.font="12px system-ui";c.textAlign="center";c.textBaseline="middle";
  const used=[];
  for(const e of rotulos(d)){
    const p=e.coords[Math.floor(e.coords.length/2)],x=px(p),y=py(p)-12,w=c.measureText(e.nombre).width+12;
    if(used.some(a=>Math.abs(a.x-x)<(a.w+w)/2&&Math.abs(a.y-y)<19))continue;
    used.push({x,y,w});c.fillStyle="#0b1421";c.fillRect(x-w/2,y-9,w,18);
    c.fillStyle="#e2e8f0";c.fillText(e.nombre,x,y);
  }
  c.textAlign="left";c.textBaseline="alphabetic";
  c.fillStyle="#dbeafe";c.font="bold 20px system-ui";c.fillText("Estado de la red vial",902,129);
  for(const [i,r] of resumen(d,t).entries()){
    const y=155+i*45;c.fillStyle=r.color;c.fillRect(904,y,12,12);
    c.fillStyle="#e2e8f0";c.font="15px system-ui";c.fillText(r.label,925,y+11);
    c.textAlign="right";c.fillText(num(r.n)+" · "+num(r.p)+"%",1235,y+11);c.textAlign="left";
    c.fillStyle="#263445";c.fillRect(904,y+19,330,5);c.fillStyle=r.color;c.fillRect(904,y+19,330*r.p/100,5);
  }
  c.fillStyle="#dbeafe";c.font="bold 17px system-ui";c.fillText("Evolución de 24 h",904,443);
  graficoHoras(c,d,t,904,468,330,136);
  c.fillStyle="#94a3b8";c.font="13px system-ui";c.fillText(d.dias[Math.floor(t/24)].evento.slice(0,42),904,648);
  c.fillText("Geometría © OpenStreetMap contributors · Tramos, no rutas recomendadas",31,695);
  c.textAlign="right";c.fillText("Hora local de Puno · UTC−5",1248,695);c.restore();
}

export async function montarTrafico(root,{video=false,alSalir=()=>{},fuente=()=>{},sesion=()=>{}}={}){
  const p={...initial,...prefs()};
  root.innerHTML=`
    <div class="tf-controls">
      <label>Fuente del dataset<select data-t="fuente"><option value="candelaria">Candelaria 2026 (simulado)</option><option value="real">Observaciones reales del servidor</option><option value="archivo">Archivo guardado en el servidor</option><option value="local">Subir un archivo de mi PC</option></select></label>
      <label data-t="catalogo-label" hidden>Dataset del servidor<select data-t="catalogo"></select></label>
      <label data-t="file-label" hidden>Archivo CSV, JSON o Excel<input type="file" data-t="file" accept=".csv,.json,.xlsx"></label>
      <label>Desde<input data-t="desde" type="date"></label><label>Hasta<input data-t="hasta" type="date"></label>
      <button data-t="cargar" class="tf-primary">Cargar dataset</button>
      <a data-t="csv" class="tf-button" href="#" hidden>Descargar CSV</a>
      <a data-t="json" class="tf-button" href="#" hidden>Descargar JSON</a>
      <button data-t="guardar-archivo" hidden>Guardar para video</button>
      ${video?'':'<a class="tf-button" href="/panel/#/video">Preparar video</a>'}
    </div>
    <div class="tf-status" data-t="status" role="status">Cargando dataset…</div>
    <div data-t="workspace" hidden>
      <div class="tf-timeline">
        <div><b data-t="momento"></b><small data-t="evento"></small></div>
        <label>Fecha<select data-t="fecha"></select></label><label>Hora<select data-t="hora">${Array.from({length:24},(_,h)=>`<option value="${h}">${hh(h)}</option>`).join("")}</select></label>
        <button data-t="prev" aria-label="Hora anterior">−1 h</button><button data-t="play" class="tf-primary">Reproducir</button><button data-t="next" aria-label="Hora siguiente">+1 h</button>
        <label>Velocidad<select data-t="ritmo"><option value="1">1 h/s</option><option value="2" selected>2 h/s</option><option value="4">4 h/s</option><option value="8">8 h/s</option></select></label>
        <input data-t="slider" type="range" min="0" max="167" value="0" aria-label="Línea de tiempo horaria">
      </div>
      ${video?`<section class="tf-card tf-video-actions"><div class="tf-controls"><label>Inicio del video<select data-t="vdesde"></select></label><label>Fin del video<select data-t="vhasta"></select></label><button data-t="grabar" class="tf-primary">Generar video WebM</button><button data-t="cancelar" hidden>Cancelar</button><a data-t="descarga" class="tf-button" hidden>Descargar video</a></div><p data-t="video-progress" role="status">El video usa la velocidad de reproducción seleccionada arriba.</p></section>`:""}
      <div class="tf-grid">
        <div class="tf-map-col">
          <div class="tf-map" data-t="map"></div>
          <div class="tf-legend">${ESTADOS.map((a,i)=>`<span><i style="background:${a[2]}"></i>${a[1]}${i===0?" ≥75%":i===1?" 50–74%":i===2?" <50%":""}</span>`).join("")}</div>
        </div>
        <aside class="tf-side">
          <section class="tf-card"><h3>Estado de la red vial</h3><div data-t="kpis"></div><h3 class="tf-sub">Evolución durante el día</h3><canvas data-t="chart" width="340" height="141"></canvas><small>Distribución por número de tramos; la línea blanca indica la hora.</small></section>
          <section class="tf-card"><h3>Explorar calles</h3><div class="tf-search"><input data-t="search" placeholder="Buscar por nombre" aria-label="Buscar calle"><select data-t="filter" aria-label="Estado"><option value="all">Todos los estados</option>${ESTADOS.map((a,i)=>`<option value="${i}">${a[1]}</option>`).join("")}</select></div><div data-t="streets" class="tf-streets"></div></section>
          <section class="tf-card"><h3 data-t="street-title">Selecciona una calle</h3><div data-t="street-detail">Pulsa una calle del mapa o de la lista para consultar su velocidad.</div><canvas data-t="street-chart" width="340" height="105" hidden></canvas></section>
        </aside>
      </div>
      ${video?`<section class="tf-card tf-video"><h3>Vista previa y resultado del video</h3><canvas data-t="video-canvas" width="1280" height="720"></canvas><video data-t="revisar" controls hidden></video><small>El video dibuja la geometría vial de OpenStreetMap sin imágenes del mapa base para poder exportarlo incluso sin acceso a tiles externos.</small></section>`:""}
    </div>`;
  const $=k=>root.querySelector('[data-t="'+k+'"]');
  let d=null,t=0,map=null,layer=null,renderer=null,paths=[],timer=null,selected=-1,closed=false,loading=0,recording=null,downloadURL=null,archivos=[];
  $("fuente").value=["candelaria","real","archivo"].includes(p.fuente)?p.fuente:"candelaria";$("desde").value=p.desde;$("hasta").value=p.hasta;
  function guardar(){if(d)save({fuente:d.fuente,archivo_id:d.archivo_id,desde:d.dias[0].fecha,hasta:d.dias.at(-1).fecha,fecha:d.dias[Math.floor(t/24)].fecha,hora:t%24});}
  async function solicitar(ruta,op={}){
    const r=await fetch("/api/admin/trafico/"+ruta,{credentials:"same-origin",...op});
    if(r.status===401){sesion();throw new Error("Inicia sesión en el panel para consultar el tráfico.");}
    if(!r.ok){let e;try{e=await r.json();}catch{}throw new Error(typeof e?.detail==="string"?e.detail:"No se pudo cargar el dataset. Revisa el formato y las fechas.");}
    return r.json();
  }
  async function catalogo(id){
    archivos=await solicitar("archivos");
    if(closed)return;
    $("catalogo").innerHTML=archivos.length?archivos.map(a=>`<option value="${enc(a.id)}">${enc(a.nombre)}${a.desde?" · "+a.desde+" a "+a.hasta:""}</option>`).join(""):'<option value="">No hay archivos guardados</option>';
    if(id&&archivos.some(a=>a.id===id))$("catalogo").value=id;
  }
  function rangoArchivo(){
    const a=archivos.find(x=>x.id===$("catalogo").value);
    $("desde").value=a?.desde||"";$("hasta").value=a?.hasta||"";
  }
  function ajustarFuente(reset=false){
    const f=$("fuente").value;
    $("catalogo-label").hidden=f!=="archivo";$("file-label").hidden=f!=="local";
    $("cargar").textContent=f==="local"?"Subir y cargar dataset":"Cargar dataset";
    if(!reset)return;
    if(f==="archivo"){rangoArchivo();if(!archivos.length)$("status").textContent="No hay datasets guardados. Guarda uno desde Datos o sube un archivo de tu PC.";}
    else if(f==="local"){$("desde").value="";$("hasta").value="";$("status").textContent="CSV, JSON o Excel de observaciones por arista (hasta 100 MB). Deja las fechas vacías para detectar el periodo, o selecciona hasta 7 días.";}
    else {$("desde").value=f==="candelaria"?"2026-02-05":today();$("hasta").value=f==="candelaria"?"2026-02-11":today();}
  }
  function stop(){clearInterval(timer);timer=null;$("play").textContent="Reproducir";}
  function estilo(i){const k=estado(d.matriz[t*d.n+i]);return {color:ESTADOS[k][2],weight:i===selected?7:(k===2||k===3?4.4:3),opacity:k>=4?.55:.95,dashArray:k===3?"6 5":null};}
  function seleccionar(i,zoom=false){selected=i;if(zoom)map.fitBounds(paths[i].getBounds(),{maxZoom:17,padding:[45,45]});pintar();}
  function calles(){
    const q=$("search").value.toLowerCase().trim(),f=$("filter").value;
    const list=d.aristas.map((e,i)=>({e,i,r:d.lectura(t,i)})).filter(x=>(!q||x.e.nombre.toLowerCase().includes(q))&&(f==="all"||x.r.estado===+f));
    list.sort((a,b)=>(a.e.nombre==="Sin nombre OSM")-(b.e.nombre==="Sin nombre OSM")||[3,2,1,0,5,4].indexOf(a.r.estado)-[3,2,1,0,5,4].indexOf(b.r.estado)||a.e.nombre.localeCompare(b.e.nombre));
    $("streets").innerHTML=list.slice(0,32).map(({e,i,r})=>`<button data-i="${i}" class="tf-street"><i style="background:${ESTADOS[r.estado][2]}"></i><span>${enc(e.nombre)}<small>${ESTADOS[r.estado][1]}</small></span><b>${r.vel==null?"—":num(r.vel)+" km/h"}</b></button>`).join("")+(!list.length?"<p>No hay tramos que coincidan.</p>":list.length>32?`<small>${num(list.length)} tramos; busca por nombre para afinar.</small>`:"");
  }
  function detalle(){
    if(selected<0)return;
    const e=d.aristas[selected],r=d.lectura(t,selected);
    $("street-title").textContent=e.nombre;
    $("street-detail").innerHTML=`<b style="color:${ESTADOS[r.estado][2]}">${ESTADOS[r.estado][1]}</b><dl><dt>Fecha y hora</dt><dd>${etiqueta(d,t)}</dd><dt>Velocidad</dt><dd>${r.vel==null?"Sin observaciones":num(r.vel)+" km/h"}</dd><dt>Referencia</dt><dd>${num(e.vel_libre)} km/h</dd><dt>Longitud</dt><dd>${num(e.longitud_m)} m</dd>${r.m==null?"":"<dt>Observaciones</dt><dd>"+r.m+"</dd>"}</dl>`;
    $("street-chart").hidden=false;historial($("street-chart").getContext("2d"),d,t,selected,340,105);
  }
  function pintar(){
    if(!d||closed)return;
    $("momento").textContent=etiqueta(d,t);$("evento").textContent=d.dias[Math.floor(t/24)].evento;
    $("fecha").value=String(Math.floor(t/24));$("hora").value=String(t%24);$("slider").value=t;
    for(let i=0;i<paths.length;i++) paths[i].setStyle(estilo(i));
    if(selected>=0)paths[selected].bringToFront();
    $("kpis").innerHTML=resumen(d,t).map(r=>`<div class="tf-kpi"><span><i style="background:${r.color}"></i>${r.label}</span><b>${num(r.n)} <small>${num(r.p)}%</small></b><div><i style="width:${r.p}%;background:${r.color}"></i></div></div>`).join("");
    const c=$("chart").getContext("2d");c.clearRect(0,0,340,141);graficoHoras(c,d,t,5,6,330,110);
    calles();detalle();
    if(video&&!recording)renderFotograma($("video-canvas"),d,t);
    guardar();
  }
  function paso(v){t=Math.max(0,Math.min(d.horas-1,v));pintar();}
  function run(){if(timer){stop();return;}if(t===d.horas-1)paso(0);$("play").textContent="Pausar";timer=setInterval(()=>{if(t===d.horas-1)stop();else paso(t+1);},1000/+ $("ritmo").value);}
  async function cargar(){
    if(recording)return;
    stop();const seq=++loading;$("status").textContent="Cargando…";$("cargar").disabled=true;
    try{
      let f=$("fuente").value;
      const q=new URLSearchParams();
      if($("desde").value)q.set("desde",$("desde").value);
      if($("hasta").value)q.set("hasta",$("hasta").value);
      if(f==="local"){
        const file=$("file").files[0];
        if(!file)throw new Error("Selecciona un archivo de tu computadora.");
        if(file.size>100*1024*1024)throw new Error("El archivo supera 100 MB.");
        q.set("nombre",file.name);$("status").textContent="Subiendo y validando el archivo…";
        const meta=await solicitar("importar?"+q,{method:"POST",body:file,headers:{"Content-Type":"application/octet-stream"}});
        if(closed||seq!==loading)return;
        await catalogo(meta.id);$("fuente").value=f="archivo";ajustarFuente();rangoArchivo();
        q.delete("nombre");q.set("desde",meta.desde);q.set("hasta",meta.hasta);
      }
      let raw;
      if(f==="archivo"){
        if(!$("catalogo").value)throw new Error("Elige un archivo del servidor.");
        q.set("id",$("catalogo").value);raw=await solicitar("archivo?"+q);
      }else{
        q.set("fuente",f);raw=await solicitar("dataset?"+q);
      }
      const nuevo=interpretar(raw);if(closed||seq!==loading)return;
      const anterior={...initial,...prefs()};d=nuevo;selected=-1;
      t=Math.max(0,d.dias.findIndex(x=>x.fecha===anterior.fecha))*24+(anterior.hora??12);
      if(t>=d.horas)t=0;
      $("workspace").hidden=false;fuente(d.fuente==="archivo"?"archivo":d.fuente!=="real");
      $("desde").value=d.dias[0].fecha;$("hasta").value=d.dias.at(-1).fecha;
      if(!map){
        map=L.map($("map"),{preferCanvas:true,zoomSnap:.25,zoomDelta:.5}).setView([-15.8402,-70.0219],14);
        instalarMapaBase(map);
      }
      if(layer)layer.remove();layer=L.layerGroup().addTo(map);renderer=renderer||L.canvas({padding:.3});
      paths=d.aristas.map((e,i)=>L.polyline(e.coords.map(([lon,lat])=>[lat,lon]),{...estilo(i),renderer}).on("click",()=>seleccionar(i)).on("mouseover",ev=>{
        const r=d.lectura(t,i);ev.target.bindTooltip(enc(e.nombre)+" · "+ESTADOS[r.estado][1]+(r.vel==null?"":" · "+num(r.vel)+" km/h"),{sticky:true}).openTooltip();
      }).addTo(layer));
      for(const e of rotulos(d)){
        const [lon,lat]=e.coords[Math.floor(e.coords.length/2)];
        L.tooltip({permanent:true,direction:"top",className:"tf-road-name",opacity:.92,interactive:false}).setLatLng([lat,lon]).setContent(enc(e.nombre)).addTo(layer);
      }
      map.invalidateSize();map.fitBounds(L.latLngBounds(d.aristas.flatMap(e=>e.coords.map(([lon,lat])=>[lat,lon]))),{padding:[12,12]});
      $("fecha").innerHTML=d.dias.map((a,i)=>`<option value="${i}">${a.fecha}</option>`).join("");$("slider").max=d.horas-1;
      $("status").textContent=(d.nombre_dataset?d.nombre_dataset+" · ":"")+d.aviso+(d.corredor?" "+d.corredor:"")+" · "+num(d.n*d.horas)+" tramos-hora (incluye sin datos).";
      const descargaQ=new URLSearchParams({desde:d.dias[0].fecha,hasta:d.dias.at(-1).fecha});
      if(d.fuente==="archivo"){
        descargaQ.set("id",d.archivo_id);
        $("csv").href="/api/admin/trafico/archivo/descargar?"+descargaQ+"&formato=csv";
        $("json").href="/api/admin/trafico/archivo/descargar?"+descargaQ+"&formato=json";
      }else{
        descargaQ.set("fuente",d.fuente);
        $("csv").href="/api/admin/trafico/dataset.csv?"+descargaQ;
        $("json").href="/api/admin/trafico/dataset.json?"+descargaQ;
      }
      $("csv").hidden=$("json").hidden=false;$("guardar-archivo").hidden=d.fuente==="archivo";
      $("street-title").textContent="Selecciona una calle";$("street-detail").textContent="Pulsa una calle del mapa o de la lista.";$("street-chart").hidden=true;
      if(video){const opts=Array.from({length:d.horas},(_,i)=>`<option value="${i}">${etiqueta(d,i)}</option>`).join("");$("vdesde").innerHTML=opts;$("vhasta").innerHTML=opts;$("vhasta").value=d.horas-1;}
      pintar();
    }catch(e){if(!closed&&seq===loading)$("status").textContent=e.message+(d?" Se conserva el dataset anterior.":"");}
    finally{if(!closed&&seq===loading)$("cargar").disabled=false;}
  }
  $("fuente").onchange=()=>ajustarFuente(true);
  $("catalogo").onchange=rangoArchivo;
  $("guardar-archivo").onclick=async()=>{
    if(!d||d.fuente==="archivo"||recording)return;
    $("guardar-archivo").disabled=true;
    try{
      const q=new URLSearchParams({fuente:d.fuente,desde:d.dias[0].fecha,hasta:d.dias.at(-1).fecha});
      const meta=await solicitar("guardar?"+q,{method:"POST"});await catalogo(meta.id);
      if(!closed)$("status").textContent="Dataset guardado en el servidor: "+meta.nombre+". Disponible en Preparar video → Archivo guardado.";
    }catch(e){if(!closed)$("status").textContent=e.message;}finally{if(!closed)$("guardar-archivo").disabled=false;}
  };
  $("cargar").onclick=cargar;$("fecha").onchange=()=>paso(+$("fecha").value*24+t%24);$("hora").onchange=()=>paso(Math.floor(t/24)*24+ +$("hora").value);
  $("slider").oninput=()=>paso(+$("slider").value);$("prev").onclick=()=>paso(t-1);$("next").onclick=()=>paso(t+1);$("play").onclick=run;$("ritmo").onchange=()=>{if(timer){stop();run();}};
  $("search").oninput=calles;$("filter").onchange=calles;$("streets").onclick=e=>{const b=e.target.closest("[data-i]");if(b)seleccionar(+b.dataset.i,true);};
  if(video){
    $("grabar").onclick=async()=>{
      if(recording)return;stop();
      const a=+$("vdesde").value,b=+$("vhasta").value,rate=+$("ritmo").value;
      if(a>b){$("video-progress").textContent="El final debe ser posterior o igual al inicio.";return;}
      if(!window.MediaRecorder||!$("video-canvas").captureStream){$("video-progress").textContent="Este navegador no permite grabar Canvas. Usa Chrome o Edge.";return;}
      const mime=["video/webm;codecs=vp9","video/webm;codecs=vp8","video/webm"].find(v=>MediaRecorder.isTypeSupported(v));
      if(!mime){$("video-progress").textContent="WebM no disponible en este navegador.";return;}
      const canvas=$("video-canvas");renderFotograma(canvas,d,a);
      let stream,rec,finished,chunks=[],job={cancel:false};recording=job;
      $("grabar").disabled=true;$("cargar").disabled=true;$("play").disabled=true;$("cancelar").hidden=false;$("descarga").hidden=true;$("revisar").hidden=true;
      try{
        stream=canvas.captureStream(15);rec=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:2800000});
        finished=new Promise((resolve,reject)=>{rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};rec.onstop=resolve;rec.onerror=e=>reject(e.error||new Error("Error de grabación"));});
        rec.start();
        const snapshot=d;
        for(let i=a;i<=b&&!job.cancel&&!closed;i++){
          renderFotograma(canvas,snapshot,i);$("video-progress").textContent=`Generando ${i-a+1}/${b-a+1} horas · ${etiqueta(snapshot,i)}`;await wait(1000/rate);
        }
        rec.stop();await finished;
        if(job.cancel||closed){if(!closed)$("video-progress").textContent="Grabación cancelada.";return;}
        const blob=new Blob(chunks,{type:"video/webm"});if(!blob.size)throw new Error("No se produjo un video.");
        if(downloadURL)URL.revokeObjectURL(downloadURL);downloadURL=URL.createObjectURL(blob);
        $("descarga").href=downloadURL;$("descarga").download=`puno_${snapshot.fuente}_${snapshot.dias[a/24|0].fecha}.webm`;$("descarga").hidden=false;
        $("revisar").src=downloadURL;$("revisar").hidden=false;$("video-progress").textContent="Video listo para revisar y descargar · "+num(blob.size/1024)+" KB.";
      }catch(e){if(!closed)$("video-progress").textContent=e.message;}
      finally{if(rec?.state==="recording")rec.stop();stream?.getTracks().forEach(track=>track.stop());recording=null;if(!closed){$("grabar").disabled=false;$("cargar").disabled=false;$("play").disabled=false;$("cancelar").hidden=true;}}
    };
    $("cancelar").onclick=()=>{if(recording)recording.cancel=true;};
  }
  alSalir(()=>{closed=true;stop();if(recording)recording.cancel=true;if(map)map.remove();if(downloadURL)URL.revokeObjectURL(downloadURL);});
  try{await catalogo(p.archivo_id);}catch(e){if(!closed)$("status").textContent=e.message;}
  if(closed)return;
  ajustarFuente();
  if($("fuente").value==="archivo"&&!$("catalogo").value)ajustarFuente(true);
  else await cargar();
}
