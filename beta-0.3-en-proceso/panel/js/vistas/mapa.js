import { montarTrafico } from "../trafico.js";
export async function render(main,ctx){
 const root=document.createElement("div");root.className="tf-root";main.append(root);
 const links=document.createElement("p");links.innerHTML='<a href="#/mapa_historico">Ver cobertura, nodos y perfiles históricos</a>';main.append(links);
 await montarTrafico(root,{alSalir:fn=>ctx.alSalir(fn),fuente:sim=>ctx.fuente(sim)});
}
