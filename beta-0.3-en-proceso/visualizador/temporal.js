import { montarTrafico } from "/panel/js/trafico.js";
montarTrafico(document.getElementById("trafico"),{
  alSalir:fn=>window.addEventListener("pagehide",fn,{once:true}),
  sesion:()=>{document.getElementById("ingresar").hidden=false;}
});
