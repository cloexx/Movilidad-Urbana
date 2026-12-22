// Mapa base sin claves comerciales. Las capas de tráfico se dibujan siempre
// con la geometría local del dataset y no dependen de las imágenes externas.
export function instalarMapaBase(mapa,{oscuro=true}={}){
  const credit='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>';
  mapa.attributionControl.addAttribution(credit);
  const local=L.layerGroup();
  const osm=L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{
    maxZoom:20,maxNativeZoom:19,attribution:credit,updateWhenIdle:true,
    className:oscuro?"puno-osm-dark":""
  });
  let fallos=0;
  const aviso="Mapa base no disponible · red vial local";
  osm.on("tileload",()=>{fallos=0;mapa.attributionControl.removeAttribution(aviso);});
  osm.on("tileerror",()=>{
    if(++fallos>=3&&mapa.hasLayer(osm)){
      mapa.removeLayer(osm);local.addTo(mapa);
      mapa.attributionControl.addAttribution(aviso);
    }
  });
  mapa.on("baselayerchange",e=>{
    if(e.layer===osm){fallos=0;mapa.attributionControl.removeAttribution(aviso);}
  });
  osm.addTo(mapa);
  L.control.layers({"OpenStreetMap":osm,"Solo red vial local":local},null,{position:"topright",collapsed:false}).addTo(mapa);
}
